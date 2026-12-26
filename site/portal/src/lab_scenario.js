// ---- a scenario in the laboratory: which laws a set of choices touches (the owner, 26 December 2026) --------------------------
// The simulator and Lovlab share one code in the address: n1:pension=0_1_2,tech=1 for Norway, k1:0301:sfo4,kin0 for a kommune. A value is one
// number for all terms, or one for each term with "_" between. Lovlab shows the value furthest from today and sends the code on as it came.
// Which sections a choice touches is an AI model's reading (/scenario-laws), unreviewed. Nothing here says what a choice would cost or lead to.
const labScenario = (() => {
  const GROUPS = [["change", "Reglene må endres, slik KI leser dem", "må endres"], ["may_change", "Reglene må kanskje endres, slik KI leser dem", "må kanskje endres"], ["treaty", "En internasjonal avtale setter grenser, slik KI leser reglene", "er bundet av en internasjonal avtale"], ["yearly", "Stortinget bestemmer det hvert år, slik KI leser reglene", "følger Stortingets årlige vedtak"], ["today", "Dagens regler åpner for det, slik KI leser dem", "åpner for det i dag"]];
  const GOALS = [["needs", "Grunnleggende behov"], ["resources", "Statens ressurser"], ["environment", "Miljøet"], ["trade", "Verden og handel"], ["value", "Verdiskaping"], ["tools", "Verktøy for alle fem: åpen KI, programvare og roboter"], [null, "Andre valg"]];
  const AMOUNT = /^-?\d+(\.\d+)?$/;
  // The code read: { world, kommune, asked: [{ choice, values }], unread: [what could not be read] }, or null when it is no code at all.
  function read(code) {
    const m = /^([nk])1:(?:(\d{4}):)?(.*)$/.exec(code || "");
    if (!m) return null;
    const asked = [], unread = [];
    for (const part of m[3].split(",").filter(Boolean)) {
      const [choice, value = "1", ...more] = part.split("="), values = value.split("_");
      if (more.length || !/^\w+$/.test(choice) || !values.every(v => AMOUNT.test(v)) || asked.some(a => a.choice === choice)) unread.push(part);
      else asked.push({ choice, values: values.map(Number) });
    }
    return { world: m[1], kommune: m[2] || null, asked, unread };
  }
  const furthest = (values, today) => values.reduce((far, v) => Math.abs(v - today) > Math.abs(far - today) ? v : far, today);
  // Each choice that differs from today, with the sections for the way or ways it goes. A plan can go up in one term and down in another.
  function touched(code, choices) {
    const known = [], unknown = [...code.unread];
    for (const a of code.asked) {
      const c = choices.find(x => x.world === code.world && x.choice === a.choice);
      if (!c || a.values.some(v => v < c.least || v > c.most)) { unknown.push(a.choice); continue; }
      // Some choices change by themselves on today's course. One value for all terms is held against each of them.
      const course = c.course || [c.today], pairs = Array.from({ length: Math.max(course.length, a.values.length) }, (_, i) => [a.values[Math.min(i, a.values.length - 1)], course[Math.min(i, course.length - 1)]]);
      const ways = [pairs.some(([v, now]) => v > now) ? "up" : null, pairs.some(([v, now]) => v < now) ? "down" : null].filter(Boolean);
      if (ways.length) known.push({ ...c, values: a.values, value: furthest(a.values, c.today), laws: c.laws.filter(l => ways.includes(l.direction)) });
    }
    return { known, unknown };
  }
  const sectionsIn = (rows, group) => new Set(rows.flatMap(c => c.laws).filter(l => l.law_group === group).map(l => l.section_id)).size;
  // The simulator's own numbers, and said to be so: where it starts is a premise, not a measured figure. A difference from today has no start to show.
  function valueWords(c) {
    if (!c.unit) return "";
    const difference = c.shown === "from_today", words = v => (difference && v > 0 ? "+" : "") + (c.shown === "percent" ? v * 100 : v).toLocaleString("nb-NO", { maximumFractionDigits: 2 }) + " " + c.unit + (difference ? " sammenlignet med i dag" : "");
    return (difference ? "" : "Simulatoren starter på " + words(c.today) + ". Det er ikke et målt tall. ") + (new Set(c.values).size > 1 ? "I scenarioet skifter det fra periode til periode, og går lengst til " : "I scenarioet: ") + words(c.value) + ".";
  }
  const nameOf = l => docName(l.document_title, l.document_short_title) + " " + sectionName(l.section_number);

  // One line first: how many sections must change, and what the rest is.
  function summary(known) {
    const change = sectionsIn(known, "change"), rest = GROUPS.slice(1).map(([g, , words]) => [sectionsIn(known, g), words]).filter(([n]) => n).map(([n, words]) => number(n) + " " + words);
    return (change ? "KI mener at " + number(change) + (change === 1 ? " paragraf må endres." : " paragrafer må endres.") : "KI fant ingen paragraf som må endres.") + (rest.length ? " Av de andre paragrafene KI fant: " + rest.join(", ") + "." : "");
  }
  function lawLine(l, kept) {
    const own = sectionOwnTitle(l.section_number, l.section_title);
    const tries = (kept.find(k => k.id === l.section_id) || {}).tries;
    return el("li", { class: "lab-effect" + (l.law_group === "change" ? " lab-break" : "") }, el("div", {}, el("strong", {}, link("section/" + enc(l.section_id), nameOf(l))), own ? ": " + own : ""), l.in_force_state === "not_in_force" ? el("p", {}, el("span", { class: "tag strong" }, "Vedtatt, men gjelder ikke ennå")) : null, el("p", {}, (l.document_kind === "law" ? "Loven" : "Forskriften") + " sier: «" + l.quote + "»"), el("p", {}, el("strong", {}, "KI: "), l.why),
      el("p", { class: "not-in-note" }, link("lab/" + enc(l.section_id), ["change", "may_change"].includes(l.law_group) ? "Skriv en ny ordlyd" : "Åpne paragrafen i laben"), tries ? " (du har " + number(tries) + " forsøk)" : ""));
  }
  function choiceBox(c, kept) {
    const groups = GROUPS.map(([g, title]) => [title, c.laws.filter(l => l.law_group === g)]).filter(([, laws]) => laws.length);
    return el("section", { class: "group" }, el("h2", { class: "small" }, c.title), c.unit ? el("p", {}, valueWords(c)) : null,
      groups.length ? groups.map(([title, laws]) => [el("h3", {}, title), el("ul", { class: "lab-effects" }, laws.map(l => lawLine(l, kept)))]) : el("p", {}, "KI har ikke koblet dette valget til en paragraf. Det betyr ikke at reglene åpner for det."));
  }
  // The start page: every choice, by goal, with a link for each way it can go.
  function startPage(choices) {
    const list = (world, rows) => el("ul", { class: "list" }, rows.map(c => el("li", {}, el("strong", {}, c.title), ": ", c.unit
      ? [["up", "mer", c.most], ["down", "mindre", c.least]].filter(([way]) => c.laws.some(l => l.direction === way)).flatMap(([, words, to], i) => [i ? " · " : "", el("a", { href: "#lab/scenario/" + enc(world + "1:" + c.choice + "=" + to), "aria-label": c.title + ", " + words }, words)])
      : link("lab/scenario/" + enc(world + "1:" + c.choice), "se reglene"))));
    const tied = choices.filter(c => c.laws.length), country = tied.filter(c => c.world === "n"), local = tied.filter(c => c.world === "k");
    return [el("p", { class: "lead" }, "Velg noe du vil endre. Da ser du hvilke paragrafer KI mener berøres, og om de må endres. Listen er ikke komplett."),
      el("section", { class: "group" }, el("h2", { class: "small" }, "For landet"), GOALS.map(([goal, title]) => [title, country.filter(c => (c.goal || null) === goal)]).filter(([, rows]) => rows.length).map(([title, rows]) => [el("h3", {}, title), list("n", rows)])),
      local.length ? el("section", { class: "group" }, el("h2", { class: "small" }, "For kommunene"), list("k", local)) : null];
  }
  async function open(code) {
    const body = await api("/scenario-laws"), choices = body.data, given = code ? read(code) : null, first = choices.flatMap(c => c.laws)[0];
    visit("Lab: scenario");
    const { known, unknown } = given ? touched(given, choices) : { known: [], unknown: [] }, kept = labBench.keptSections();
    show(trailBar(), el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast")),
      el("p", { class: "crumbs" }, link("lab", "Lovlab"), given ? [" › ", link("lab/scenario", "Scenarioer")] : ""),
      el("h1", { class: "small" }, "Hvilke regler må endres?"),
      code && !given ? el("p", { class: "error" }, "Vi kunne ikke lese scenarioet i lenken. Velg noe under i stedet.") : null,
      unknown.length ? el("p", { class: "error" }, "Dette i lenken kjenner vi ikke, så det er ikke med: " + unknown.join(", ") + ".") : null,
      given && known.length ? [el("p", { class: "lead" }, summary(known))] : given && !unknown.length ? el("p", {}, "Scenarioet er likt dagens kurs i simulatoren, så det er ingen endring å se på.") : null,
      first ? el("p", { class: "soft" }, "KI har lest hvilke paragrafer valgene berører (" + first.generated_by.model + " " + first.generated_by.version + ", " + day(first.written_on) + "). ", notReviewed(), " Listen er ikke komplett. Tallene for valgene er simulatorens egne, ikke målte tall.") : null,
      given ? known.map(c => choiceBox(c, kept)) : null,
      given && known.length ? el("p", {}, link("lab/scenario", "Velg noe annet")) : startPage(choices));
    foot(body);
  }
  return { read, touched, summary, valueWords, open };
})();
