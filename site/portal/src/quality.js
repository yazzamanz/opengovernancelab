// ---- how people say they are doing: SSB's survey of the quality of life, for the whole country and beside a ministry (issue #1276) ----
// Every share, mean and number who answered is SSB's own, with its table beside it (ogl_publish.qualityoflife). The margin, and whether a change or a
// difference is larger than chance, are our rough reckoning and say so in words. Which measure lies near a ministry is AI's proposal, in its KI box,
// and the figures stand outside the box. Nothing here is for one kommune, and nothing says what caused a difference.
const quality = (() => {
const qOne = n => n === null || n === undefined ? "–" : n.toLocaleString("nb-NO", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const qPc = n => n === null || n === undefined ? "–" : qOne(n) + " %";
const qSigned = n => (n > 0 ? "+" : n < 0 ? "−" : "±") + qOne(Math.abs(n));
const Q_FACT = () => el("span", { class: "tag q-tag q-fact" }, "Fakta fra SSB"), Q_OURS = () => el("span", { class: "tag q-tag q-ours" }, "Regnet ut av oss");
const qTableLink = s => outside(s.url, "tabell " + s.table);
const qWide = (words, ...rows) => el("div", { class: "q-wrap", tabindex: "0", role: "region", "aria-label": words }, el("table", { class: "rows plain q-table" }, el("caption", {}, words), ...rows));
const qHead = (...cells) => el("thead", {}, el("tr", {}, cells.filter(c => c !== null).map(c => el("th", { scope: "col" }, c))));   // a column a table does not have gets no heading (issue #1547)
const qOwnHeading = (id, words) => el("h2", { id: "q-" + id, tabindex: "-1" }, words);   // the page gives its own, with its own ids
const qTd = (words, ...content) => el("td", { "data-head": words }, ...content);   // on a small screen the head stands before each value
const qAnswered = n => n === null || n === undefined ? "–" : number(n);

// A change in words: how many percentage points, and whether it is larger than chance can give (our reckoning).
function qMoved(c, since) {
  if (!c || c.points === undefined) return "Kan ikke sammenlignes med " + since + ".";
  return "Endringen fra " + since + " er " + qSigned(c.points) + " prosentpoeng, og den " + (c.beyond_chance ? "er større enn det tilfeldigheter kan gi." : "kan ikke skilles fra tilfeldigheter (±" + qOne(c.margin) + ").");
}
const qLowerFirst = words => words.charAt(0).toLowerCase() + words.slice(1);   // "EU/EØS" further in keeps its capitals
const qShortMove = c => !c || c.points === undefined ? "–" : qSigned(c.points) + (c.beyond_chance ? " (større enn tilfeldig)" : " (kan være tilfeldig)");
const qMissing = f => f.missing && f.missing.length ? el("span", { class: "soft" }, f.missing.join(" ")) : "–";

// The years of one measure for one group, every year SSB has, with a year it has none for said in SSB's words.
const qYears = s => el("details", { class: "q-years" }, el("summary", {}, "Alle år: " + qLowerFirst(s.title) + ", " + qLowerFirst(s.shown_as)),
  qWide("Andel som " + s.low_is + ", hvert år. " + s.shown_as + ".", qHead("År", "Andel", "Usikkerhet", s.has_mean ? "Snitt (0–10)" : null, "Antall svar"),
    el("tbody", {}, s.years.map(y => el("tr", {}, el("th", { scope: "row" }, String(y.year)), qTd("Andel", y.low === null ? qMissing(y) : qPc(y.low)), qTd("Usikkerhet", y.margin === null ? "–" : "±" + qOne(y.margin)),
      s.has_mean ? qTd("Snitt (0–10)", qOne(y.mean)) : null, qTd("Antall svar", qAnswered(y.answered)))))),
  el("p", { class: "soft source" }, "Slik står det hos SSB: «" + s.ssb_measure + "», «" + s.ssb_group + "», «" + s.ssb_low + "»" + (s.ssb_mean ? ", «" + s.ssb_mean + "»" : "") + ". Kilde: SSB, ", qTableLink(s), ". Usikkerheten er regnet ut av oss."));

const Q_LIMITS = ["Tallene er fra en spørreundersøkelse, så de er usikre. Vi viser hvor mange som svarte, og kaller ikke en liten endring fra ett år til et annet en endring.",
  "Noen grupper svarer sjeldnere enn andre. SSB vekter svarene for å rette opp noe av dette.",
  "Bare folk som er 18 år eller eldre og ikke bor på institusjon, er spurt. Tallene sier ingenting om barn.",
  "En forskjell mellom grupper viser ikke hva som er årsaken. Tallene sier ikke at en lov, et tilskudd eller en tjeneste har gjort livet bedre eller verre.",
  "SSB har ikke tall for hver kommune. Vi viser ingen tall for en enkelt kommune."];
const qLimits = q => el("div", { class: "q-limits" }, el("h3", {}, "Dette må du vite om tallene"), el("ul", {}, Q_LIMITS.map(t => el("li", {}, t))),
  el("p", { class: "soft" }, Q_OURS(), " Usikkerheten (±) er regnet ut av oss: 1,96 ganger standardfeilen til andelen, som om de som svarte, var trukket helt tilfeldig. SSB vekter svarene, så den virkelige usikkerheten er noe større. ",
    "En endring kalles større enn tilfeldig bare når den er større enn usikkerheten i begge årene til sammen. Les mer om undersøkelsen hos ", outside(q.about, "SSB"), "."));

// One row per measure for everyone: the newest share, the margin, the change from the year before and from the first year, the mean, and how many answered.
function qMeasuresTable(q) {
  const y = q.newest_year;
  return qWide("Hvor mange som har det dårlig på hvert område, " + y + ". Hele landet, 18 år og eldre. Kilde: SSB.",
    qHead("Område", "Andel " + y, "Usikkerhet", "Endring fra " + (y - 1), "Endring fra første år", "Snitt (0–10)", "Antall svar", "Tabell"),
    el("tbody", {}, q.measures.map(s => { const n = s.newest || {};
      return el("tr", {}, el("th", { scope: "row" }, s.title, el("br"), el("span", { class: "soft" }, s.low_is)), qTd("Andel " + y, n.low === undefined ? "–" : qPc(n.low)), qTd("Usikkerhet", n.margin ? "±" + qOne(n.margin) : "–"),
        qTd("Endring fra " + (y - 1), qShortMove(s.since_last_year)), qTd("Endring fra første år", s.since_first && s.since_first.points !== undefined ? qShortMove(s.since_first) + " fra " + s.since_first.from : "–"),
        qTd("Snitt (0–10)", s.has_mean ? qOne(n.mean) : "–"), qTd("Antall svar", qAnswered(n.answered)), qTd("Tabell", qTableLink(s))); })));
}

// The groups that differ most from everyone, in SSB's figures, beyond what chance can give. A sort by the figure itself: no score.
function qDiffering(q) {
  const lists = q.differing.map(d => [d.measure, d.groups]).filter(([, rows]) => rows.length);
  if (!lists.length) return null;
  const title = id => (q.measures.find(s => s.measure === id) || {}).title || id;
  return el("div", {}, el("h3", {}, "Det du kanskje ikke spurte om: hvem som skiller seg ut"),
    el("p", {}, Q_FACT(), Q_OURS(), " Gruppene under har det klart verre eller bedre enn alle sett under ett, mer enn tilfeldigheter kan gi. De største forskjellene står først. Det sier ikke hva som er årsaken."),
    lists.map(([id, rows]) => { const all = q.measures.find(s => s.measure === id);
      return el("div", {}, el("h4", {}, title(id) + ": andel som " + all.low_is),
        el("ul", { class: "q-groups" }, rows.map(g => el("li", {}, el("strong", {}, g.shown_as), " (" + g.division.toLowerCase() + "): " + qPc(g.low) + " ±" + qOne(g.margin) + ", mot " + qPc(all.newest.low) + " for alle. ",
          qSigned(g.against_whole.points) + " prosentpoeng. " + qAnswered(g.answered) + " svarte. ", g.note ? el("span", { class: "soft" }, g.note + " ") : null, el("span", { class: "soft" }, "Kilde: SSB, ", outside(g.url, "tabell " + g.table), ".")))));
    }));
}

// The page for the whole country: what is going on first, in facts, then the groups that stand out, then every measure, then the limits.
function qCountryPart(q, heading = qOwnHeading) {
  if (!q || !q.measures.length) return el("section", {}, heading("livskvalitet", "Hvordan folk har det"), el("p", {}, "Tallene fra SSBs undersøkelse om livskvalitet finnes ikke i dataene våre akkurat nå."));
  const life = q.measures.find(s => s.measure === "livet"), y = q.newest_year;
  const worst = q.measures.filter(s => s.newest && s.newest.low !== null).sort((a, b) => b.newest.low - a.newest.low)[0];
  const beyond = q.measures.filter(s => s.since_last_year && s.since_last_year.beyond_chance);
  const said = [life && life.newest ? [qPc(life.newest.low) + " av dem som er 18 år eller eldre, er lite fornøyd med livet sitt i " + y + " (" + qAnswered(life.newest.answered) + " svarte). ", qMoved(life.since_last_year, String(y - 1))] : null,
    worst ? "Flest har det dårlig med " + worst.title.toLowerCase() + ": " + qPc(worst.newest.low) + " " + worst.low_is + "." : null,
    beyond.length ? "Endret fra " + (y - 1) + " til " + y + ", mer enn tilfeldigheter kan gi: " + beyond.map(s => s.title.toLowerCase() + " (" + qSigned(s.since_last_year.points) + " prosentpoeng)").join(", ") + "."
      : "Ingen av områdene har endret seg mer enn tilfeldigheter kan gi fra " + (y - 1) + " til " + y + "."].filter(Boolean);
  return el("section", { class: "q-part" }, heading("livskvalitet", "Hvordan folk har det"),
    el("p", { class: "lead" }, "SSB spør voksne hvert år hvordan de har det. Tallene viser hvordan folk har det, men ikke hva lovene og tjenestene har gjort med det."),
    el("div", { class: "q-summary" }, el("h3", {}, "Kort sagt"), el("p", {}, Q_FACT(), Q_OURS()), el("ul", {}, said.map(s => el("li", {}, s))),
      el("p", { class: "soft source" }, "Kilde: SSB, ", qTableLink(life || q.measures[0]), ". Om noe er større enn tilfeldig, er regnet ut av oss.")),
    qDiffering(q), el("h3", {}, "Alle områdene, hele landet"), qMeasuresTable(q), q.measures.map(qYears), qLimits(q));
}

// The page of a ministry: each measure a model tied to it, in a KI box with its reason, and SSB's figures for everyone and the groups it named beside the box.
function qMinistryPart(q, heading = qOwnHeading) {
  const tie = t => { const s = t.whole; if (!s) return null;
    const rows = [s, ...t.groups], y = s.newest && s.newest.year;
    const box = kiBlock("proposal", t, { about: s.title }, el("p", {}, t.why), el("p", { class: "soft" }, "Tallene står under, hos ", outside(s.url, "SSB, tabell " + s.table), "."));
    if (!box) return null;   // a proposal without its mark is not shown, and neither are the figures it chose
    return el("div", { class: "q-tie" }, el("h3", {}, s.title), box,
      el("p", {}, Q_FACT(), Q_OURS(), " Andel som " + s.low_is + (y ? ", " + y : "") + "."),
      qWide(s.title + ": andel som " + s.low_is + ". Kilde: SSB, tabell " + s.table + ".", qHead("Gruppe", "Andel", "Usikkerhet", "Endring fra året før", "Antall svar"),
        el("tbody", {}, rows.map(g => { const n = g.newest || {};
          return el("tr", {}, el("th", { scope: "row" }, g.shown_as, g.note ? [el("br"), el("span", { class: "soft" }, g.note)] : null), qTd("Andel", n.low === undefined ? qMissing(g.years[g.years.length - 1]) : qPc(n.low)),
            qTd("Usikkerhet", n.margin ? "±" + qOne(n.margin) : "–"), qTd("Endring fra året før", qShortMove(g.since_last_year)), qTd("Antall svar", qAnswered(n.answered))); }))),
      el("p", { class: "soft source" }, "Kilde: SSB, ", qTableLink(s), t.groups.some(g => g.table !== s.table) ? [" og ", [...new Set(t.groups.filter(g => g.table !== s.table).map(g => g.table))].map((n, i) => [i ? ", " : "", outside("https://www.ssb.no/statbank/table/" + n, "tabell " + n)])] : null, "."), rows.map(qYears)); };
  const shown = q && q.ties.length ? q.ties.map(tie).filter(Boolean) : [];
  if (!shown.length) return null;
  return el("section", { class: "q-part" }, heading("livskvalitet", "Hvordan folk har det"),
    el("p", { class: "lead" }, "Tall fra SSBs undersøkelse om livskvalitet. Hvilke områder som ligger nær departementet, og hvilke grupper det er verdt å se på, er et forslag fra KI. Tallene er SSBs."),
    shown, qLimits(q));
}

return { countryPart: qCountryPart, ministryPart: qMinistryPart };
})();
