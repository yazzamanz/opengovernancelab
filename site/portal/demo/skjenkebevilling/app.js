"use strict";
/* Oppførselen til demosiden. Reglene ligger i engine.js.
 *
 * Skjemaet i index.html er tilstanden. Hver endring gjør det samme: read() leser skjemaet, og
 * update() skriver alle svarene på nytt. Bare vedtaket og kontrollene huskes utenfor skjemaet.
 * Ingenting lagres eller sendes.
 */
(() => {
  const byId = id => document.getElementById(id);
  const all = selector => [...document.querySelectorAll(selector)];

  /* ---------- Oppdiktede saker ---------- */

  const CASES = {
    restaurant: {
      place: "Serveringssted 1", kind: "spisested", event: "et oppdiktet jubileum med 80 gjester",
      hours: { 1: ["11:00", "24:00"], 2: ["11:00", "24:00"], 3: ["13:00", "24:00"] },
      statements: { police: "clean", social_services: "clean" },
      controls: [], form: {},
    },
    bar: {
      place: "Serveringssted 2", kind: "bar", event: "en oppdiktet konsertkveld med 120 gjester",
      hours: { 1: ["15:00", "02:00"], 2: ["15:00", "02:00"], 3: ["15:00", "02:00"] },
      statements: { police: "remarks", social_services: "none" },
      controls: [
        { on: "2027-04-10", breaches: ["served_intoxicated", "no_alcohol_free_choice"], part_of_unsound_operation: [], warned: true, answered: true, decided: true },
        { on: "2027-08-21", breaches: ["outside_hours"], part_of_unsound_operation: [], warned: true, answered: true, decided: true },
      ],
      form: { "deputy-test": false, "breach-served_intoxicated": true },
    },
    festival: {
      place: "Arrangør 1", kind: "festival", event: "en oppdiktet festival med 1500 gjester",
      hours: { 1: ["12:00", "23:30"], 2: ["12:00", "23:30"], 3: ["13:00", "23:30"] },
      statements: { police: "clean", social_services: "clean" },
      controls: [],
      form: {
        "licence": "single_event", "groups": "1,2", "first-day": "2027-06-12", "complete-on": "2027-02-01",
        "decided-on": "2027-04-14", "arrived-on": "2027-04-16", "litres-1": "1200", "litres-2": "300", "sold-1": "1500", "sold-2": "250",
      },
    },
  };

  // De som kan uttale seg (R05), med en fast merknad for hver.
  const BODIES = [
    { id: "police", name: "Politiet", required: true, remark: "En av eierne brøt alkoholloven i 2023." },
    { id: "social_services", name: "Sosialtjenesten", required: true, remark: "Det er mange skjenkesteder i området fra før." },
    { id: "military", name: "Den militære avdelingen", required: true, remark: "Stedet ligger nær øvingsplassen." },
    { id: "tax", name: "Skattemyndighetene", required: false, remark: "En mva-melding kom for sent i 2025." },
    { id: "district", name: "Bydelen", required: false, remark: "Naboer har klaget på støy om kvelden." },
  ];
  const bodyName = id => BODIES.find(body => body.id === id).name;

  /* ---------- Ord ---------- */

  const MISSING_FROM_APPLICATION = {
    area_drawing: "plantegning", right_to_premises: "leiekontrakt eller skjøte", owners: "eierliste",
    manager: "styrer", knowledge_test_manager: "bestått kunnskapsprøve for styreren",
    deputy: "stedfortreder", knowledge_test_deputy: "bestått kunnskapsprøve for stedfortrederen",
    outdoor_permission: "tillatelse fra den som eier grunnen ute", general_manager: "daglig leder",
    establisher_test: "bestått etablererprøve", event: "beskrivelse av anledningen",
  };
  const MISSING_FOR_PERSON = {
    age: "er ikke gammel nok", works_there: "jobber ikke på stedet",
    directs_the_serving: "bestemmer ikke over skjenkingen", passed_test: "har ikke bestått kunnskapsprøven",
  };
  const GROUPS = { 1: "gruppe 1", 2: "gruppe 2", 3: "gruppe 3" };
  const BREACHES = {
    served_under_18: "Skjenket til noen under 18 år",
    did_not_assist: "Hjalp ikke en gjest som trengte det",
    unsound_operation: "Uforsvarlig drift",
    hindered_control: "Hindret kontrollen",
    served_intoxicated: "Skjenket til noen som var åpenbart beruset",
    outside_hours: "Skjenket utenfor skjenketiden",
    spirits_to_18_or_19: "Skjenket brennevin til noen på 18 eller 19 år",
    server_too_young: "Den som skjenket, var for ung",
    intoxicated_person_inside: "Åpenbart beruset person i lokalet",
    internal_control: "Mangler ved internkontrollen",
    sales_report_late: "Oppgaven over antall liter kom for sent",
    fee_late: "Gebyret ble betalt for sent",
    manager_missing: "Brudd på kravet om styrer og stedfortreder",
    repeated_drug_sales: "Gjentatt salg av narkotika på stedet",
    repeated_discrimination: "Gjentatt diskriminering",
    no_alcohol_free_choice: "Manglet alkoholfrie alternativer",
    serving_size: "For store skjenkemål",
    brought_own_alcohol: "Gjester drakk medbrakt alkohol",
    taken_outside: "Gjester tok med alkohol ut",
    licence_condition: "Brudd på et vilkår i bevillingen",
    advertising: "Brudd på forbudet mot reklame",
    other: "Annet brudd",
  };

  const MONTHS = ["januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember"];
  const WEEKDAYS = ["søndag", "mandag", "tirsdag", "onsdag", "torsdag", "fredag", "lørdag"];

  function dateText(day) {
    const [year, month, date] = day.split("-").map(Number);
    return `${date}. ${MONTHS[month - 1]} ${year}`;
  }
  const weekday = day => WEEKDAYS[new Date(day + "T00:00:00Z").getUTCDay()];
  const number = (value, decimals = 0) => value.toLocaleString("nb-NO", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
  const kroner = value => `${number(value)} kroner`;
  const plural = (count, one, many) => `${number(count)} ${count === 1 ? one : many}`;
  const pointsText = count => plural(count, "prikk", "prikker");
  const daysText = count => plural(count, "dag", "dager");
  const capital = text => text[0].toUpperCase() + text.slice(1);
  const joined = words => (words.length < 2 ? words.join("") : `${words.slice(0, -1).join(", ")} og ${words[words.length - 1]}`);

  /* ---------- HTML ---------- */

  const list = items => `<ul>${items.map(item => `<li>${item}</li>`).join("")}</ul>`;
  /** kind er ok, wait eller stop. Uten kind er boksen nøytral. */
  const box = (kind, ...paragraphs) => `<div class="box ${kind}">${paragraphs.map(text => (text.startsWith("<ul>") ? text : `<p>${text}</p>`)).join("")}</div>`;
  const law = section => `<a href="https://lovdata.no/lov/1989-06-02-27/%C2%A7${section}" target="_blank" rel="noopener">alkoholloven § ${section}</a>`;
  const regulation = section => `<a href="https://lovdata.no/forskrift/2005-06-08-538/%C2%A7${section}" target="_blank" rel="noopener">alkoholforskriften § ${section}</a>`;
  const administrationAct = section => `<a href="https://lovdata.no/lov/1967-02-10/%C2%A7${section}" target="_blank" rel="noopener">forvaltningsloven § ${section}</a>`;
  const GUIDE = "https://www.helsedirektoratet.no/rundskriv/alkoholloven/";
  const guide1 = `<a href="${GUIDE}kapittel-1-alminnelige-bestemmelser" target="_blank" rel="noopener">Helsedirektoratets rundskriv, kapittel 1</a>`;
  const guide4 = `<a href="${GUIDE}kapittel-4-kommunale-skjenkebevillinger" target="_blank" rel="noopener">Helsedirektoratets rundskriv, kapittel 4</a>`;
  const bergenGuidelines = "<a href=\"https://www.bergen.kommune.no/api/rest/filer/V51903878\" target=\"_blank\" rel=\"noopener\">Bergens retningslinjer</a>";

  /** Skriver bare når noe er nytt, så skjermlesere ikke får det samme to ganger og fokus blir stående. */
  const written = new Map();
  function write(id, html) {
    if (written.get(id) === html) return;
    written.set(id, html);
    const focused = document.activeElement.id;
    byId(id).innerHTML = html;
    if (focused && document.activeElement.id !== focused && byId(focused)) byId(focused).focus();
  }

  const announce = text => { byId("status").textContent = text; };

  /* ---------- Deler av skjemaet som bygges her ---------- */

  const HALF_HOURS = Array.from({ length: 48 }, (_, index) => {
    const minutes = (6 * 60 + index * 30) % (24 * 60);   // Skjenkedøgnet begynner klokka 06.
    return `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${minutes % 60 ? "30" : "00"}`;
  });
  const END_TIMES = [...HALF_HOURS.slice(1), "06:00"].map(clock => (clock === "00:00" ? "24:00" : clock));
  const LAWFUL_END_TIMES = END_TIMES.slice(0, END_TIMES.indexOf("03:00") + 1);

  const options = (values, chosen) => values.map(value => `<option${value === chosen ? " selected" : ""}>${value}</option>`).join("");

  function buildHours(hours) {
    byId("hours").innerHTML = ["1", "2", "3"].map(group => `
      <fieldset data-show="group-${group}"><legend>${capital(GROUPS[group])}</legend><div class="clock">
        <label>Fra <select id="hours-${group}-from">${options(HALF_HOURS, hours[group][0])}</select></label>
        <label>Til <select id="hours-${group}-to">${options(END_TIMES, hours[group][1])}</select></label>
      </div></fieldset>`).join("");
  }

  function buildBodies(statements) {
    byId("bodies").innerHTML = BODIES.map(body => {
      const start = statements[body.id] || (body.required ? "none" : "not_asked");
      const choice = (value, text) => `<label class="option"><input type="radio" name="body-${body.id}" value="${value}"${value === start ? " checked" : ""}><span>${text}</span></label>`;
      return `<fieldset data-show="asks-${body.id}"><legend>${body.name}</legend>
        ${body.required ? "" : choice("not_asked", "Er ikke spurt")}
        ${choice("none", "Har ikke svart")}
        ${choice("clean", "Har ingen merknader")}
        ${choice("remarks", `Har merknader: «${body.remark}»`)}</fieldset>`;
    }).join("");
  }

  const POINT_NAMES = { 8: "Åtte prikker", 4: "Fire prikker", 2: "To prikker", 1: "Én prikk" };

  function buildBreaches() {
    const checkbox = (prefix, breach) => `<label class="option"><input type="checkbox" id="${prefix}-${breach}"><span>${BREACHES[breach]}</span></label>`;
    byId("breaches").insertAdjacentHTML("beforeend", [8, 4, 2, 1].map(points => `
      <details class="more breaches"${points >= 4 ? " open" : ""}><summary>${POINT_NAMES[points]} for hvert brudd</summary>
        ${Object.keys(BREACHES).filter(breach => Engine.POINTS[breach] === points).map(breach => checkbox("breach", breach)).join("")}
      </details>`).join(""));
    byId("absorbed").insertAdjacentHTML("beforeend", Object.keys(BREACHES).filter(breach => breach !== "unsound_operation")
      .map(breach => `<div data-show="found-${breach}">${checkbox("part", breach)}</div>`).join(""));
  }

  /* ---------- Tilstand utenfor skjemaet ---------- */

  let decided = false;   // Er vedtaket fattet?
  let controls = [];     // Kontrollene, med steget hver av dem er på.

  /* ---------- Lese skjemaet ---------- */

  const checked = id => byId(id).checked;
  /** Tallet eller datoen i et felt, eller null når det er tomt eller ugyldig. */
  const numberIn = id => (byId(id).value !== "" && byId(id).validity.valid ? Number(byId(id).value) : null);
  const dayIn = id => (byId(id).validity.valid && byId(id).value) || null;
  const radio = name => (document.querySelector(`input[name="${name}"]:checked`) || {}).value || "";
  const chosenText = id => byId(id).selectedOptions[0].textContent;
  const checkedTexts = name => all(`input[name="${name}"]:checked`).map(input => input.nextElementSibling.textContent);

  function readApplication() {
    const licence = byId("licence").value;
    const groups = byId("groups").value.split(",");
    const oneTime = licence === "single_event" || licence === "ambulatory";
    return {
      licence, groups, oneTime,
      firstDay: dayIn("first-day"),
      completeOn: dayIn("complete-on"),
      outdoor: !oneTime && checked("outdoor"),
      needsServingLicence: !oneTime && checked("needs-serving-licence"),
      exemption: !oneTime && checked("deputy-exemption"),
      litres: Object.fromEntries(groups.map(group => [group, numberIn("litres-" + group)])),
      local: Object.fromEntries(groups.map(group => [group, [byId(`hours-${group}-from`).value, byId(`hours-${group}-to`).value]])),
    };
  }

  function read() {
    const app = readApplication();
    const asked = app.licence === "ambulatory" ? []
      : BODIES.filter(body => body.id !== "military" || checked("military-area"))
        .map(body => ({ ...body, says: radio("body-" + body.id) }));
    const remarks = asked.filter(body => body.says === "remarks");
    const police = asked.find(body => body.id === "police");
    // Ambulerende bevilling krever ingen uttalelser. Da finnes det heller ingen merknader.
    const policeRemarks = !police ? false : { clean: false, remarks: true }[police.says] ?? null;
    const personAnswer = role => Engine.answer("person", {
      role, licence: app.licence, remarks: policeRemarks, age: numberIn(role + "-age"), works_there: checked(role + "-works"),
      directs_the_serving: role === "manager" && checked("manager-directs"), passed_test: checked(role + "-test"),
    });
    const deputyNeeded = !app.oneTime && !app.exemption;
    return {
      ...app, asked, remarks, deputyNeeded,
      place: CASES[radio("case")].place,
      kind: CASES[radio("case")].kind,
      event: CASES[radio("case")].event,
      application: Engine.answer("application", {
        licence: app.licence, outdoor: app.outdoor, deputy_exemption: app.exemption, needs_serving_licence: app.needsServingLicence,
        // Firma, sted og grupper følger alltid med den oppdiktede saken.
        has: ["business", "premises", "groups", ...all("[data-has]:checked").map(input => input.dataset.has)],
      }),
      groupsAllowed: Engine.answer("event", { what: "asks_for_groups", groups: app.groups.map(Number) }).allowed,
      ownRisk: Engine.answer("event", { what: "asks_for_the_licence", runs_it_at_own_risk: checked("own-risk") }).allowed,
      hours: app.groups.map(group => ({ group, ...Engine.answer("hours", { group, local: app.local }) })),
      statements: Engine.answer("statements", {
        licence: app.licence, military_training_area: checked("military-area"),
        received: asked.filter(body => body.says === "clean" || body.says === "remarks").map(body => body.id),
      }),
      people: [
        ...(checked("manager-named") ? [{ name: "Styrer 1", ...personAnswer("manager") }] : []),
        ...(deputyNeeded && checked("deputy-named") ? [{ name: "Stedfortreder 1", ...personAnswer("deputy") }] : []),
      ],
      outcome: radio("outcome"),
      decidedOn: dayIn("decided-on"),
      lastDay: dayIn("last-day"),
      latestEnd: app.firstDay && Engine.answer("period", { from: app.firstDay }).latest_end,
    };
  }

  /* ---------- 2. Søknaden ---------- */

  function showApplication(m) {
    const wrong = [];
    if (!m.ownRisk) wrong.push("Bevillingen kan bare gis til firmaet som driver stedet for egen regning.");
    if (!m.groupsAllowed) wrong.push("Gruppe 3 kan ikke gis alene. Stedet må også søke om gruppe 1 og 2.");
    const end = m.firstDay ? `Bevillingen kan vare til ${dateText(m.latestEnd)}, men ikke lenger.` : "Velg første dag for å se hvor lenge bevillingen kan vare.";
    write("request-result", wrong.length ? box("stop", ...wrong) : box("ok", "Dette går det an å søke om.", ...(m.oneTime ? [] : [end])));

    const missing = m.application.missing.map(field => MISSING_FROM_APPLICATION[field]);
    write("application-result", m.application.complete
      ? box("ok", "Søknaden er komplett. Nå løper fristene for kommunen.")
      : box("wait", "Søknaden er ikke komplett. Dette mangler:", list(missing), "Kommunen må be om det som mangler. Fristen løper ikke før alt er på plass."));

    const deadline = what => dateText(Engine.answer("deadline", { what, from: m.completeOn }).by);
    if (!m.application.complete) write("application-deadlines", "");
    else if (!m.completeOn) write("application-deadlines", box("wait", "Velg dagen for å se fristene."));
    else {
      write("application-deadlines", box("", `Skjenkebevillingen må være avgjort senest <strong>${deadline("decide_serving_alcohol")}</strong>.`,
        ...(m.needsServingLicence ? [`Serveringsbevillingen må være avgjort senest <strong>${deadline("decide_serving_food")}</strong>. Den bør avgjøres for seg selv når den er klar.`] : [])));
    }
  }

  /* ---------- 3. Skjenketidene ---------- */

  function showHours(m) {
    write("hours-result", m.hours.map(({ group, within_the_law: lawful, drink_up_by: drinkUpBy }) => (lawful
      ? box("ok", `${capital(GROUPS[group])}: tidene er lovlige. Glassene må være tomme klokka ${drinkUpBy}.`)
      : box("stop", `${capital(GROUPS[group])}: loven tillater ikke disse tidene. Et menneske må se på saken.`))).join(""));

    const group = byId("ask-group").value;
    const time = byId("ask-time").value;
    const guest = checked("ask-guest");
    if (!m.groups.includes(group)) {
      write("ask-result", box("stop", `Nei. Søknaden gjelder ikke ${GROUPS[group]}.`));
    } else {
      const { allowed } = Engine.answer("serving", { group, local: m.local, time, overnight_guest: guest });
      const lawful = m.hours.find(hours => hours.group === group).within_the_law;
      const why = allowed && guest && group !== "3" ? "Gjester som overnatter, kan få gruppe 1 og 2 hele døgnet."
        : lawful ? `Skjenketiden for ${GROUPS[group]} er fra ${m.local[group].join(" til ")}.`
          : "Tidene over er ikke lovlige, så de kan ikke brukes.";
      write("ask-result", box(allowed ? "ok" : "stop", `<strong>${allowed ? "Ja" : "Nei"}</strong>, klokka ${time} er det ${allowed ? "lov" : "ikke lov"}. ${why}`));
    }

    const direction = byId("clocks-go").value;
    const ends = byId("clocks-end").value;
    const { stop_at: stopAt } = Engine.answer("event", { what: "clocks_change", clocks_go: direction, serving_ends: ends });
    const twice = direction === "back" && ends >= "02:00" && ends <= "03:00";
    write("clocks-result", box("", `Skjenkingen må stoppe klokka <strong>${stopAt}</strong>${twice ? ", første gang klokka viser det" : ""}.`));
  }

  /* ---------- 4. Uttalelser ---------- */

  function showStatements(m) {
    if (m.licence === "ambulatory") {
      write("statements-result", box("ok", "Ambulerende bevilling krever ingen uttalelser. Saken kan avgjøres."));
    } else if (m.statements.may_be_decided) {
      write("statements-result", box("ok", "Alle som må svare, har svart."));
    } else {
      write("statements-result", box("wait", "Saken kan ikke avgjøres ennå. Disse må svare først:", list(m.statements.missing.map(bodyName)),
        "Kommer det ikke noe svar etter fire uker, går saken til en leder."));
    }
    const lines = m.people.map(person => {
      if (person.missing.length) return box("stop", `${person.name} kan ikke godkjennes: ${joined(person.missing.map(field => MISSING_FOR_PERSON[field]))}.`);
      if (person.handled_by === "system") return box("ok", `${person.name} oppfyller kravene. Godkjenningen er en del av vedtaket.`);
      return box("wait", `${person.name} oppfyller kravene systemet kan sjekke. Politiet har merknader eller har ikke svart, så et menneske må vurdere det.`);
    });
    if (!checked("manager-named")) lines.push(box("stop", "Styrer er ikke ført opp i søknaden."));
    if (m.deputyNeeded && !checked("deputy-named")) lines.push(box("stop", "Stedfortreder er ikke ført opp i søknaden."));
    if (m.exemption) lines.push(box("wait", "Stedet søker om å slippe stedfortreder. Et menneske avgjør det under vurderingen."));
    write("people-result", lines.join(""));
  }

  /* ---------- 5. Vurdering og vedtak ---------- */

  const hoursLawful = m => m.hours.every(hours => hours.within_the_law);
  const peopleApproved = m => m.people.every(person => person.missing.length === 0);

  function showFacts(m) {
    const remarks = m.remarks.length ? `Merknader fra ${joined(m.remarks.map(body => body.name.toLowerCase()))}` : "Ingen merknader";
    const rows = [
      ["Søknaden", m.application.complete ? "Komplett" : "Mangler noe"],
      ["Drikkene", m.groupsAllowed ? capital(joined(m.groups.map(group => GROUPS[group]))) : "Gruppe 3 kan ikke gis alene"],
      ["Skjenketidene", hoursLawful(m) ? "Innenfor loven" : "Utenfor loven"],
      ["Uttalelser som kreves", m.licence === "ambulatory" ? "Ingen" : m.statements.may_be_decided ? "Alle har svart" : `Mangler svar fra ${joined(m.statements.missing.map(body => bodyName(body).toLowerCase()))}`],
      ["Merknader", remarks],
      ["Søkerens svar", m.remarks.length === 0 ? "Ikke nødvendig" : chosenText("reply")],
      ["Styrer og stedfortreder", peopleApproved(m) ? "Oppfyller kravene som er sjekket" : "Oppfyller ikke alle krav"],
    ];
    write("facts", `<table><caption>Dette har systemet samlet</caption><tbody>${rows.map(([name, value]) => `<tr><th scope="row">${name}</th><td>${value}</td></tr>`).join("")}</tbody></table>`);
    write("ceiling-result", {
      none: "Kommunen har ikke bestemt noe høyeste antall.",
      free: "Det er plass til to bevillinger til.",
      full: "Taket er nådd. Et menneske må likevel se på denne saken og skrive hvorfor svaret blir ja eller nei.",
    }[byId("ceiling").value]);
  }

  /** Det som må på plass før vedtaket kan fattes. Systemet sier aldri hva svaret bør bli. */
  function whatStopsTheDecision(m) {
    const stops = [];
    const stop = (when, text) => { if (when) stops.push(text); };
    stop(!m.application.complete, "Søknaden mangler noe. <a href=\"#soknad\">Se hva.</a>");
    stop(!m.statements.may_be_decided, "Noen som må uttale seg, har ikke svart. <a href=\"#uttalelser\">Se hvem.</a>");
    if (m.remarks.length) {
      stop(!byId("reply").value, "Søkeren har ikke fått se merknadene og svare. <a href=\"#uttalelser\">Gå til merknadene.</a>");
      stop(!byId("conduct").value, "Et menneske må vurdere merknadene.");
    }
    stop(!m.outcome, "Velg om kommunen gir bevilling eller avslår.");
    stop(!m.decidedOn, "Velg dato for vedtaket.");
    stop(m.decidedOn && m.completeOn && m.decidedOn < m.completeOn, "Vedtaket har en dato før søknaden var komplett.");
    if (m.outcome === "no") stop(!checkedTexts("reason-no").length, "Velg minst én grunn til avslaget.");
    if (m.outcome === "yes") {
      stop(!checkedTexts("reason-yes").length, "Velg minst én grunn til at kommunen sier ja.");
      stop(!m.ownRisk, "Søkeren driver ikke stedet for egen regning og kan ikke få bevilling.");
      stop(!m.groupsAllowed, "Gruppe 3 kan ikke gis alene.");
      stop(!hoursLawful(m), "Skjenketidene er utenfor loven. <a href=\"#tider\">Endre tidene.</a>");
      stop(!peopleApproved(m), "Styreren eller stedfortrederen oppfyller ikke kravene. <a href=\"#uttalelser\">Se hvorfor.</a>");
      stop(m.exemption && !byId("exemption-answer").value, "Et menneske må avgjøre om stedet kan slippe stedfortreder.");
      stop(m.exemption && byId("exemption-answer").value === "no", "Stedet må ha en stedfortreder før det kan få bevilling.");
      stop(!m.firstDay, "Velg første dag stedet vil skjenke. <a href=\"#soknad\">Gå til søknaden.</a>");
      stop(m.firstDay && m.decidedOn && m.firstDay < m.decidedOn, "Første dag for bevillingen er før vedtaket. <a href=\"#soknad\">Endre første dag.</a>");
      if (!m.oneTime) {
        stop(!m.lastDay, "Velg siste dag for bevillingen.");
        stop(m.lastDay && m.firstDay && m.lastDay < m.firstDay, "Siste dag er før første dag.");
        stop(m.lastDay && m.firstDay && m.lastDay > m.latestEnd, `Siste dag kan ikke være senere enn ${m.firstDay && dateText(m.latestEnd)}.`);
      }
    }
    return stops;
  }

  function showDecision(m) {
    const stops = whatStopsTheDecision(m);
    const notes = [];
    if (m.remarks.length && byId("conduct").value === "serious" && m.outcome === "yes") {
      notes.push("Du har vurdert merknadene som alvorlige. Handler de om vandelen til søkeren, kan ikke kommunen gi bevilling: loven krever uklanderlig vandel.");
    }
    if (m.completeOn && m.decidedOn) {
      const { by } = Engine.answer("deadline", { what: "decide_serving_alcohol", from: m.completeOn });
      if (m.decidedOn > by) notes.push(`Fristen på fire måneder gikk ut ${dateText(by)}. Kommunen må forklare forsinkelsen, men stedet har ikke fått bevilling av seg selv.`);
    }
    const state = decided ? box("ok", "Vedtaket er fattet. <a href=\"#brev\">Se brevet.</a> Endrer du noe i saken, må du fatte vedtaket på nytt.")
      : stops.length ? box("wait", "Dette gjenstår før vedtaket kan fattes:", list(stops))
        : box("", "Alt som må være gjort før vedtaket, er gjort.");
    write("decision-result", notes.map(note => box("wait", note)).join("") + state);
  }

  /* ---------- 6. Brevet og klage ---------- */

  const STAMP = "<p class=\"stamp\">Demo. Oppdiktet sak.</p>";

  function feeOf(m, day) {
    return Engine.answer("fee", {
      licence: m.licence, day, asks_for_lower: checked("asks-lower"), local_fee: numberIn("local-fee"),
      litres: checked("report-missing") ? null : m.litres,
    });
  }

  function feeInLetter(m) {
    const year = m.firstDay.slice(0, 4);
    if (!Engine.ratesFor(m.firstDay)) return `Gebyret for ${year} er ikke klart, for satsene finnes ikke ennå.`;
    const { fee } = feeOf(m, m.firstDay);
    const amount = fee === null ? `Kommunen setter gebyret for ${year} når den vet mer.` : `Gebyret for ${year} er ${kroner(fee)}.`;
    return m.licence === "ambulatory" ? amount : `${amount} Oppgaven over hvor mange liter dere solgte, må vi ha senest 1. mars ${Number(year) + 1}. Den fristen er oppdiktet.`;
  }

  function grantInLetter(m) {
    const conditions = checkedTexts("condition");
    const granted = [
      `Drikk: ${joined(m.groups.map(group => GROUPS[group]))}`,
      `Sted: ${m.place}, ${m.outdoor ? "inne og ute" : "bare inne"}`,
      `Type drift: ${m.kind}`,
      ...m.groups.map(group => `Skjenketid for ${GROUPS[group]}: fra ${m.local[group].join(" til ")}`),
      m.oneTime ? `Gjelder bare ${m.event}, ${dateText(m.firstDay)}` : `Gjelder fra ${dateText(m.firstDay)} til og med ${dateText(m.lastDay)}`,
    ];
    if (m.oneTime) granted[1] = `Sted: området til ${m.place}`;
    const people = m.deputyNeeded ? "Styrer 1 er godkjent som styrer, og Stedfortreder 1 som stedfortreder."
      : `Styrer 1 er godkjent som ${m.oneTime ? "ansvarlig person" : "styrer. Dere trenger ikke stedfortreder"}.`;
    return `<h4>Dette har dere fått</h4>${list(granted)}
      <h4>Ansvarlige personer</h4><p>${people}${m.oneTime ? "" : " Dere må si fra med en gang når noen av dem slutter, og når stedet får ny eier."}</p>
      <h4>Vilkår</h4>${conditions.length ? `${list(conditions)}<p>Brudd på et vilkår ${m.oneTime ? "kan få betydning neste gang dere søker" : "gir prikker. Tolv prikker på to år gir minst en uke uten bevilling"}.</p>` : "<p>Kommunen har ikke satt egne vilkår.</p>"}
      <h4>Gebyr</h4><p>${feeInLetter(m)}</p>`;
  }

  function whyInLetter(m) {
    const heard = m.asked.filter(body => body.says === "clean" || body.says === "remarks")
      .map(body => (body.says === "clean" ? `${body.name} hadde ingen merknader.` : `${body.name} skrev: «${body.remark}»`));
    const answer = byId("reply").value === "none" ? "Dere ville ikke svare på merknadene." : `Dere svarte: «${chosenText("reply")}».`;
    const judged = byId("conduct").value === "serious" ? "Vi mener at merknadene er alvorlige, og de har telt mot dere." : "Vi mener at merknadene ikke er alvorlige nok til å stoppe søknaden.";
    return `<h4>Hvorfor</h4><p>Ingen har krav på skjenkebevilling. Vi har lagt vekt på dette:</p>
      ${list(checkedTexts(m.outcome === "yes" ? "reason-yes" : "reason-no"))}
      ${heard.length ? list(heard) : ""}${m.remarks.length ? `<p>${answer} ${judged}</p>` : ""}`;
  }

  function showLetter(m) {
    if (!decided) {
      write("letter", box("wait", "Det er ikke noe brev ennå. Kommunen må fatte vedtaket først. <a href=\"#vedtak\">Gå til vedtaket.</a>"));
      return;
    }
    const yes = m.outcome === "yes";
    const rules = [law("1-7a"), law("4-2"), ...(m.licence === "ordinary" ? [] : [law(m.oneTime ? "4-5" : "1-6")]),
      ...(yes ? [law("4-4"), law("1-7c"), regulation("6-2")] : []), ...(yes && checkedTexts("condition").length ? [law("4-3")] : [])];
    write("letter", `<article class="letter" aria-labelledby="letter-title">${STAMP}
      <p>Eksempel kommune, ${dateText(m.decidedOn)}<br>Til firmaet som driver ${m.place}</p>
      <h3 id="letter-title">${yes ? "Dere har fått skjenkebevilling" : "Søknaden om skjenkebevilling er avslått"}</h3>
      ${yes ? grantInLetter(m) : ""}${whyInLetter(m)}
      <h4>Reglene vi har brukt</h4><p>Vi har brukt ${joined(rules)}. Begrunnelsen følger ${administrationAct("24")} og ${administrationAct("25")}.</p>
      <h4>Dere kan klage</h4><p>Fristen er tre uker fra dere fikk dette brevet. Send klagen til kommunen. Endrer vi ikke vedtaket, avgjør statsforvalteren klagen. Statsforvalteren ser bare på om vedtaket er lovlig.</p>
      <p>Dere kan se dokumentene i saken. Dere kan også be om at vedtaket ikke settes i verk før klagen er avgjort. Det står i ${administrationAct("27")}.</p>
      <p>Hilsen Eksempel kommune</p>${STAMP}</article>`);
    const { in_the_register: inRegister } = Engine.answer("event", { what: "licence_decided", licence: m.licence });
    write("register-result", `Politiet og skattemyndighetene skal ha beskjed. Bevillingen ${inRegister ? "skal føres" : "skal ikke føres"} i Bevillingsregisteret.`);
  }

  function showComplaint(m) {
    const arrived = dayIn("arrived-on");
    if (!arrived) return write("complaint-result", box("wait", "Velg dagen brevet kom fram."));
    if (decided && arrived < m.decidedOn) return write("complaint-result", box("wait", "Brevet kan ikke ha kommet fram før vedtaket."));
    const { by } = Engine.answer("deadline", { what: "complain", from: arrived });
    const threeWeeks = Engine.addDays(arrived, 21);
    const moved = by === threeWeeks ? [] : [`Tre uker ender ${weekday(threeWeeks)} ${dateText(threeWeeks)}. Det er helg eller helligdag, så fristen flyttes.`];
    return write("complaint-result", box("", `Stedet må klage senest <strong>${weekday(by)} ${dateText(by)}</strong>.`, ...moved));
  }

  /* ---------- 7. Gebyr og oppgjør ---------- */

  function feeTable(m, rates) {
    const rows = m.groups.map(group => {
      const rate = rates.ore["group_" + group];
      const litres = m.litres[group];
      return `<tr><th scope="row">${capital(GROUPS[group])}</th><td class="number">${number(litres)}</td><td class="number">${number(rate / 100, 2)}</td><td class="number">${number(litres * rate / 100, 2)}</td></tr>`;
    });
    const sum = m.groups.reduce((total, group) => total + m.litres[group] * rates.ore["group_" + group], 0) / 100;
    return `<table><caption>Regnestykket, i kroner</caption><thead><tr><th scope="col">Drikk</th><th scope="col" class="number">Liter</th><th scope="col" class="number">Sats</th><th scope="col" class="number">Til sammen</th></tr></thead>
      <tbody>${rows.join("")}<tr><th scope="row" colspan="3">Sum</th><td class="number">${number(sum, 2)}</td></tr><tr><th scope="row" colspan="3">Minstegebyr</th><td class="number">${number(rates.ore.minimum / 100, 2)}</td></tr></tbody></table>`;
  }

  function showFee(m) {
    const year = byId("fee-year").value;
    const day = year + "-07-01";
    const rates = Engine.ratesFor(day);
    if (!rates) {
      const stop = box("stop", `Satsene for ${year} finnes ikke ennå. Demoen regner ikke med gamle satser.`);
      write("fee-table", "");
      write("fee-result", stop);
      write("settlement-result", stop);
      return;
    }
    const ambulatory = m.licence === "ambulatory";
    const { fee, handled_by: handledBy } = feeOf(m, day);
    write("fee-table", ambulatory || fee === null ? "" : feeTable(m, rates));
    if (fee === null) {
      write("fee-result", box("wait", ambulatory ? "Skriv kommunens pris per gang." : "Antall liter mangler. Et menneske må anslå det og sette gebyret."));
    } else {
      const notes = [];
      if (ambulatory && numberIn("local-fee") > fee) notes.push(`Kommunens pris er høyere enn forskriften tillater. Grensen er ${kroner(rates.ore.ambulatory / 100)}, og kommunen må rette prisen.`);
      if (handledBy === "person") notes.push("Stedet har bedt om lavere gebyr. Et menneske avgjør det. Fram til da gjelder dette beløpet.");
      write("fee-result", box(notes.length ? "wait" : "ok", `Gebyret er <strong>${kroner(fee)}</strong>${ambulatory ? " per gang" : ` for ${year}`}.`, ...notes));
    }
    showSettlement(m, day);
  }

  function showSettlement(m, day) {
    if (m.licence === "ambulatory") return;
    const sold = Object.fromEntries(m.groups.map(group => [group, numberIn("sold-" + group)]));
    const settles = checked("settles");
    const { to_pay: toPay } = Engine.answer("settlement", { day, kommune_settles: settles, sold, expected: checked("report-missing") ? null : m.litres });
    if (!settles) write("settlement-result", box("", "Kommunen gjør ikke opp. Da betaler ingen mer, og ingen får penger igjen."));
    else if (toPay === null) write("settlement-result", box("wait", "Antall liter mangler. Et menneske må gjøre opp."));
    else {
      const answer = toPay > 0 ? `Stedet skal betale <strong>${kroner(toPay)}</strong> til.`
        : toPay < 0 ? `Stedet skal ha <strong>${kroner(-toPay)}</strong> igjen.` : "Det er ingenting å gjøre opp.";
      write("settlement-result", box("", answer, ...(checked("asks-lower") ? ["Fikk stedet lavere gebyr, må et menneske gjøre opp."] : [])));
    }
  }

  /* ---------- 8. Kontroll og prikker ---------- */

  function newControl() {
    const breaches = Object.keys(BREACHES).filter(breach => checked("breach-" + breach));
    const unsound = breaches.includes("unsound_operation");
    return {
      on: dayIn("breach-on"), breaches, warned: false, answered: false, decided: false,
      part_of_unsound_operation: unsound ? breaches.filter(breach => breach !== "unsound_operation" && checked("part-" + breach)) : [],
    };
  }

  function showNewControl(control) {
    if (!control.breaches.length) write("new-control-result", box("", "Kryss av for minst ett brudd."));
    else if (!control.on) write("new-control-result", box("wait", "Velg dagen bruddet skjedde."));
    else write("new-control-result", box("", `Denne kontrollen gir <strong>${pointsText(Engine.pointsOfControl(control))}</strong> etter forskriften.`));
  }

  const breachLine = (control, breach) => (control.part_of_unsound_operation.includes(breach)
    ? `${BREACHES[breach]}: regnet med i uforsvarlig drift` : `${BREACHES[breach]}: ${pointsText(Engine.POINTS[breach])}`);

  function controlCard(control, index) {
    const points = pointsText(Engine.pointsOfControl(control));
    const reportBy = Engine.answer("deadline", { what: "send_control_report", from: control.on }).by;
    const answerBy = Engine.answer("deadline", { what: "answer_control_report", from: reportBy }).by;
    const step = (name, text) => `<label class="option"><input type="checkbox" id="${name}-${index}" data-step="${name}"${control[name] ? " checked" : ""}><span>${text}</span></label>`;
    const rest = control.decided ? box("ok", `Kommunen har vedtatt ${points}.`) : `
      <p>Stedet skal ha rapporten senest ${dateText(reportBy)}. Får det rapporten den dagen, må det svare senest ${dateText(answerBy)}.</p>
      ${step("warned", "Stedet er varslet om prikkene")}${step("answered", "Stedet har fått svare")}
      <button type="button" id="give-${index}" data-control="give">Vedta ${points}</button>`;
    return `<div class="case" data-index="${index}"><h4>Brudd ${dateText(control.on)}</h4>${list(control.breaches.map(breach => breachLine(control, breach)))}${rest}
      <button type="button" class="quiet" id="drop-${index}" data-control="drop">Fjern kontrollen<span class="visually-hidden"> ${dateText(control.on)}</span></button></div>`;
  }

  function decidedPoints(m) {
    const given = {
      licence: m.licence, controls: controls.filter(control => control.decided),
      transferred_on: dayIn("transferred-on"), last_breach_in_earlier_withdrawal: dayIn("earlier-withdrawal"),
    };
    return { ...Engine.answer("points", given), counted: Engine.countedControls(given) };
  }

  function showPoints(points) {
    write("control-list", controls.length ? controls.map(controlCard).join("") : "<p>Ingen kontroller med brudd ennå. Legg til en over.</p>");
    const waiting = controls.filter(control => !control.decided).length;
    write("points-result", box(points.withdrawn_days ? "stop" : "",
      `Stedet har <strong>${pointsText(points.in_two_years)}</strong> som teller.`,
      points.withdrawn_days ? `Det gir <strong>${daysText(points.withdrawn_days)}</strong> uten bevilling. Kommunen må varsle og vedta det selv.` : `Det er ${pointsText(12 - points.in_two_years)} igjen til grensen på tolv.`,
      ...(waiting ? [`${plural(waiting, "kontroll", "kontroller")} venter på vedtak og er ikke med i summen.`] : [])));
  }

  function showWithdrawal(m, points) {
    const day = dayIn("withdrawal-decided");
    const start = dayIn("withdrawal-starts");
    const lastBreach = points.counted.length ? points.counted[points.counted.length - 1].on : "";
    if (!points.withdrawn_days) return;
    if (!day || !start) write("withdrawal-result", box("wait", "Velg begge datoene."));
    else if (day < lastBreach) write("withdrawal-result", box("wait", `Vedtaket må komme etter det siste bruddet, ${dateText(lastBreach)}.`));
    else if (start < day) write("withdrawal-result", box("wait", "Første dag uten bevilling kan ikke være før vedtaket."));
    else {
      const { by } = Engine.answer("deadline", { what: "carry_out_withdrawal", from: day });
      const end = Engine.addDays(start, points.withdrawn_days - 1);
      write("withdrawal-result", box(start > by ? "wait" : "", `Stedet kan ikke skjenke i ${daysText(points.withdrawn_days)}: fra og med ${dateText(start)} til og med <strong>${dateText(end)}</strong>.`,
        start > by ? `Inndragningen bør starte senest ${dateText(by)}. Dette er senere.` : `Inndragningen bør starte senest ${dateText(by)}.`));
    }
    write("withdrawal-letter", `<article class="letter" aria-labelledby="warning-title">${STAMP}
      <p>Eksempel kommune<br>Til firmaet som driver ${m.place}</p>
      <h4 id="warning-title">Varsel: vi vurderer å inndra skjenkebevillingen</h4>
      <p>Dette har skjedd de siste to årene:</p>
      ${list(points.counted.map(control => `${dateText(control.on)}: ${control.breaches.map(breach => breachLine(control, breach)).join("; ")}`))}
      <p>Til sammen er det ${pointsText(points.in_two_years)}. Tolv prikker eller flere på to år gir inndragning. ${capital(pointsText(points.in_two_years))} gir ${daysText(points.withdrawn_days)} uten bevilling. Det følger av ${regulation("10-2")} og ${regulation("10-3")}, og av <a href="https://www.helsedirektoratet.no/rundskriv/alkoholforskriften-med-kommentarer/kapittel-10-inndragning-av-salgs-og-skjenkebevillinger" target="_blank" rel="noopener">Helsedirektoratets tabell over dager</a>.</p>
      <p>Dere kan svare før vi bestemmer noe. Fristen er to uker fra dere fikk varselet. Dere kan se dokumentene i saken.</p>
      <p>Hilsen Eksempel kommune</p>${STAMP}</article>`);
  }

  function showControlCount() {
    const counts = all(".control-count").map(input => numberIn(input.id));
    if (counts.includes(null)) return write("controls-result", box("wait", "Skriv et tall for hvert sted."));
    const { places_without_control: unseen, controls_left: left } = Engine.answer("controls", { controls_per_place: counts });
    return write("controls-result", left === 0 ? box("ok", "Kommunen har gjort nok kontroller i år.")
      : box("wait", `Kommunen må gjøre minst <strong>${plural(left, "kontroll", "kontroller")}</strong> til i år.`,
        unseen ? `${plural(unseen, "sted", "steder")} er ikke kontrollert ennå.` : "Alle stedene er kontrollert minst én gang."));
  }

  /* ---------- 9. Fornyelse og endringer ---------- */

  const PERIOD_ENDS = "2028-09-30";

  function showRenewal() {
    const applied = dayIn("renewal-applied");
    const day = dayIn("renewal-decided");
    if (applied && day && day < applied) return write("renewal-result", box("wait", "Kommunen kan ikke ha vedtatt noe før stedet søkte."));
    const { valid_to: validTo } = Engine.answer("renewal", { period_ends: PERIOD_ENDS, applied, decided: day });
    const why = !applied ? "Stedet har ikke søkt på nytt."
      : applied > PERIOD_ENDS ? "Søknaden kom etter at bevillingen var gått ut."
        : day && day <= PERIOD_ENDS ? "Vedtaket kom før perioden var ute."
          : day ? "Stedet søkte i tide, og vedtaket kom etter at perioden var ute." : "Stedet søkte i tide, og kommunen er ikke ferdig.";
    return write("renewal-result", box(validTo === PERIOD_ENDS ? "" : "ok", `Den gamle bevillingen gjelder til og med <strong>${dateText(validTo)}</strong>.`, why));
  }

  function showContinuation() {
    const needs = [
      ["policy-reviewed", "kommunestyret må gå gjennom alkoholpolitikken"],
      ...(checked("only-some-places") ? [["criteria-written", "kommunen må skrive kriterier"]] : []),
      ["decided-in-time", "stedet må få sitt eget vedtak i tide"],
    ];
    const { allowed } = Engine.answer("event", {
      what: "goes_on_without_application", council_reviewed_policy: checked("policy-reviewed"), only_some_places: checked("only-some-places"),
      written_criteria: checked("criteria-written"), decided_before_end: checked("decided-in-time"),
    });
    const missing = needs.filter(([id]) => !checked(id)).map(([, text]) => text);
    write("continuation-result", allowed ? box("ok", "Ja, bevillingen kan løpe videre uten ny søknad.") : box("stop", `Nei, ikke ennå: ${joined(missing)}.`));
  }

  function showTransfer() {
    const event = byId("transfer-event").value;
    const on = dayIn("transfer-on");
    if (!on) return write("transfer-result", box("wait", "Velg dagen det skjedde."));
    const applied = dayIn("transfer-applied");
    const told = checked("transfer-told");
    const { may_serve_to: until } = Engine.answer("transfer", { event, on, told_kommune: told, applied, extra_month_given: checked("transfer-extra") });
    if (until) {
      return write("transfer-result", box("ok", `Stedet kan skjenke til og med <strong>${dateText(until)}</strong>.`,
        ...(event === "sale" ? ["Et menneske må vurdere om søknaden kom raskt nok."] : [])));
    }
    const applyBy = dateText(Engine.answer("deadline", { what: "apply_after_change_of_owner", from: on }).by);
    const why = event === "bankruptcy" ? "Bevillingen faller bort ved konkurs."
      : !told ? "Kommunen har ikke fått beskjed."
        : applied ? `Søknaden kom for sent. Fristen var ${applyBy}.` : `Den nye eieren har ikke søkt. Fristen er ${applyBy}.`;
    return write("transfer-result", box("stop", "Skjenkingen må stoppe med en gang.", why));
  }

  const NEW_DECISION = { text: "Stedet må søke om nytt vedtak. Bevillingen gjelder bare lokalet og driften som står i den.", source: `${law("4-2")} og ${bergenGuidelines}` };
  const EVENT_TEXTS = {
    new_manager: { text: "Stedet må søke om å få godkjent en ny styrer med en gang. Det trenger ikke ny bevilling. Et menneske godkjenner styreren.", source: law("1-7c") },
    larger_premises: NEW_DECISION,
    new_outdoor_area: NEW_DECISION,
    new_type_of_business: NEW_DECISION,
    unused_for_a_year: { text: "Kommunen kan inndra bevillingen, men ikke når årsaken er utenfor stedets kontroll og driften snart kan starte igjen. Et menneske avgjør.", source: regulation("10-7") },
    owner_breaks_conduct_rules: { text: "Kommunen kan inndra bevillingen for resten av perioden. Det går ikke via prikker. Et menneske avgjør.", source: law("1-8") },
    many_applicants_few_places: { text: "Et menneske må velge og skrive hvorfor. Kommunen kan ikke trekke lodd.", source: `${law("1-7a")} og ${guide1}` },
  };

  function showEvent() {
    const what = byId("event-what").value;
    let answer = EVENT_TEXTS[what];
    let kind = "";
    if (what === "second_company_same_premises") {
      const { allowed } = Engine.answer("event", { what, hours_overlap: checked("hours-overlap") });
      kind = allowed ? "ok" : "stop";
      answer = { text: allowed ? "Det går an, for de to skjenker ikke på samme tid." : "Nei. To firmaer kan ikke ha bevilling i samme lokale på samme tid.", source: law("4-1") };
    } else if (what === "asks_to_make_or_import") {
      const groups = byId("production-groups").value.split(",").map(Number);
      const possible = Engine.answer("event", { what, licence: byId("production-licence").value, groups }).goes_to === "person";
      kind = possible ? "" : "stop";
      answer = {
        text: possible ? "Et menneske avgjør. Produksjonen må skje ved skjenkestedet og være en del av driften der."
          : "Nei. Stedet må ha vanlig bevilling, og gruppe 2 kan ikke gis alene.",
        source: `${law("4-2")} og ${guide4}`,
      };
    }
    write("event-result", `${box(kind, answer.text)}<p class="source">Kilde: ${answer.source}.</p>`);
  }

  /* ---------- Hva som vises ---------- */

  function showParts(m, control, points) {
    const transfer = byId("transfer-event").value;
    const event = byId("event-what").value;
    const grant = m.outcome === "yes";
    const visible = {
      "ambulatory": m.licence === "ambulatory", "not-ambulatory": m.licence !== "ambulatory",
      "one-time": m.oneTime, "lasting": !m.oneTime,
      "outdoor": m.outdoor, "serving-licence": m.needsServingLicence, "complete": m.application.complete,
      "deputy-needed": m.deputyNeeded, "exemption": m.exemption, "remarks": m.remarks.length > 0,
      "grant": grant, "grant-lasting": grant && !m.oneTime, "refuse": m.outcome === "no", "granted": decided && grant,
      "unsound": control.breaches.includes("unsound_operation") && control.breaches.length > 1,
      "withdrawal": points.withdrawn_days > 0,
      "sale": transfer === "sale", "not-bankruptcy": transfer !== "bankruptcy",
      "second-company": event === "second_company_same_premises", "own-production": event === "asks_to_make_or_import",
    };
    for (const group of ["1", "2", "3"]) visible["group-" + group] = m.groups.includes(group);
    for (const body of BODIES) visible["asks-" + body.id] = m.asked.some(asked => asked.id === body.id);
    for (const breach of Object.keys(BREACHES)) visible["found-" + breach] = control.breaches.includes(breach);
    for (const element of all("[data-show]")) element.hidden = !visible[element.dataset.show];
    for (const element of all("[data-text]")) element.textContent = m[element.dataset.text];
  }

  /** Sier fra ved feltet når et tall eller en dato er utenfor grensene. */
  function showFieldErrors() {
    for (const input of all("input[type=number], input[type=date]")) {
      const wrong = !input.validity.valid;
      const id = input.id + "-error";
      if (wrong === Boolean(byId(id))) continue;
      if (wrong) {
        const text = input.type === "date" ? `Velg en dato fra ${dateText(input.min)} til ${dateText(input.max)}.`
          : `Skriv et helt tall fra ${number(Number(input.min))} til ${number(Number(input.max))}.`;
        input.insertAdjacentHTML("afterend", `<p class="error" id="${id}" role="alert">${text}</p>`);
        input.setAttribute("aria-invalid", "true");
        input.setAttribute("aria-describedby", id);
      } else {
        byId(id).remove();
        input.removeAttribute("aria-invalid");
        input.removeAttribute("aria-describedby");
      }
    }
  }

  function update() {
    const m = read();
    const control = newControl();
    const points = decidedPoints(m);
    showParts(m, control, points);
    showFieldErrors();
    showApplication(m);
    showHours(m);
    showStatements(m);
    showFacts(m);
    showDecision(m);
    showLetter(m);
    showComplaint(m);
    showFee(m);
    showNewControl(control);
    showPoints(points);
    showWithdrawal(m, points);
    showControlCount();
    showRenewal();
    showContinuation();
    showTransfer();
    showEvent();
  }

  /* ---------- Handlinger ---------- */

  function startCase(name) {
    const chosen = CASES[name];
    for (const input of all("main input:not([name=case])")) {
      input.checked = input.defaultChecked;
      if (input.type === "number" || input.type === "date") input.value = input.defaultValue;
    }
    for (const select of all("main select")) {
      const start = [...select.options].findIndex(option => option.defaultSelected);
      select.selectedIndex = Math.max(start, 0);
    }
    buildHours(chosen.hours);
    buildBodies(chosen.statements);
    for (const [id, value] of Object.entries(chosen.form)) {
      if (typeof value === "boolean") byId(id).checked = value;
      else byId(id).value = value;
    }
    controls = chosen.controls.map(control => ({ ...control }));
    decided = false;
    update();
  }

  function suggestLastDay() {
    const from = dayIn("first-day");
    if (from) byId("last-day").value = Engine.answer("period", { from }).latest_end;
  }

  function onInput(event) {
    const input = event.target;
    if (input.name === "case") {
      startCase(input.value);
      announce("Saken er byttet, og alle felt er satt tilbake.");
      return;
    }
    if (input.id === "first-day") suggestLastDay();
    if (input.dataset.step) controls[input.closest("[data-index]").dataset.index][input.dataset.step] = input.checked;
    if (decided && input.closest("[data-decides]")) {
      decided = false;
      announce("Du endret saken. Vedtaket må fattes på nytt.");
    }
    update();
  }

  function decide() {
    const stops = whatStopsTheDecision(read());
    if (stops.length) {
      announce(`Vedtaket kan ikke fattes ennå. ${plural(stops.length, "ting", "ting")} gjenstår.`);
      byId("decision-result").scrollIntoView({ block: "center" });
      return;
    }
    decided = true;
    update();
    location.hash = "brev";
  }

  function addControl() {
    const control = newControl();
    if (!control.breaches.length || !control.on) {
      announce("Kontrollen må ha en dato og minst ett brudd.");
      byId("new-control-result").scrollIntoView({ block: "center" });
      return;
    }
    controls.push(control);
    for (const breach of all("#breaches input, #absorbed input")) breach.checked = false;
    update();
    announce("Kontrollen er lagt til.");
    byId(`warned-${controls.length - 1}`).focus();
  }

  function onControlButton(button) {
    const index = Number(button.closest("[data-index]").dataset.index);
    if (button.dataset.control === "drop") {
      controls.splice(index, 1);
      announce("Kontrollen er fjernet.");
    } else {
      const { warned, answered } = controls[index];
      if (!Engine.answer("event", { what: "wants_to_give_points", warned, place_could_answer: answered }).allowed) {
        announce("Stedet må varsles og få svare før det får prikker.");
        byId(`${warned ? "answered" : "warned"}-${index}`).focus();
        return;
      }
      controls[index].decided = true;
      announce("Prikkene er vedtatt.");
    }
    update();
    byId("add-control").focus({ preventScroll: true });
  }

  /* ---------- Én del om gangen ---------- */

  const sections = all("main > section");
  const wide = matchMedia("(min-width: 900px)");

  function showSection(moveFocus) {
    const wanted = sections.findIndex(section => "#" + section.id === location.hash);
    if (wanted < 0 && moveFocus) return;   // For eksempel hopplenken.
    const current = Math.max(wanted, 0);
    sections.forEach((section, index) => { section.hidden = index !== current; });
    for (const link of all("nav a")) {
      if (link.hash === "#" + sections[current].id) link.setAttribute("aria-current", "step");
      else link.removeAttribute("aria-current");
    }
    const title = sections[current].querySelector("h2");
    byId("menu-label").textContent = `Del ${current + 1} av ${sections.length}: ${title.textContent.replace(/^\d+\. /, "")}`;
    byId("menu").open = wide.matches;
    if (moveFocus) {
      title.focus({ preventScroll: true });
      scrollTo(0, 0);
    }
  }

  buildBreaches();
  for (const [id, times] of [["ask-time", HALF_HOURS], ["clocks-end", LAWFUL_END_TIMES]]) byId(id).innerHTML = options(times, byId(id).dataset.clock);
  startCase(radio("case"));
  showSection(false);

  document.addEventListener("input", onInput);
  byId("decide").addEventListener("click", decide);
  byId("add-control").addEventListener("click", addControl);
  byId("control-list").addEventListener("click", event => {
    const button = event.target.closest("[data-control]");
    if (button) onControlButton(button);
  });
  addEventListener("hashchange", () => showSection(true));
  wide.addEventListener("change", () => { byId("menu").open = wide.matches; });
})();
