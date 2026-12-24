// ---- what a language model has written about one kommune (issue #160), the whole country or one ministry (issue #634): what is going on, what to decide, and what it rests on ----
// The text is written earlier and let into the build through a gate (ogl_publish.kommunebrief); nothing is written here. The box (ki.js) says
// that AI wrote it, and each statement says in words whether it is a fact, an analysis or a proposal. A number after a statement
// leads straight to the source. Nothing in the box changes data: people read, check and decide.
const brief = (() => {
  const OLD_DAYS = 90;
  // Ways to work smarter, which only a ministry's brief has (ogl_publish.ministrybrief). They stand open: what it is, what it gives and what it takes.
  function ideas(rows, refs) {
    if (!rows || !rows.length) return null;
    return el("section", { class: "ki-ideas" }, el("h3", {}, "Ideer: slik kan KI, digitalisering og enklere regler hjelpe"),
      el("ul", { class: "ki-options" }, rows.map(i => el("li", {}, el("p", {}, kiTag("forslag"), " ", el("strong", {}, i.title), refs(i.facts)), el("p", {}, i.what),
        el("p", {}, el("strong", {}, "Hva det gir: "), i.gives), el("p", {}, el("strong", {}, "Hva som må på plass: "), i.needs)))));
  }
  function draw(b, name, today, wayOn, words) {   // wayOn(decision) gives the way from a decision to its workbench; words, what the page says of where its figures are from
    if (!kiMarked(b)) return null;   // the box draws nothing either; asked first, since the rest reads the row
    const w = words || { build: "tall siden henter fra SSB", figures: "Andre tall enn SSBs er fortalt med ord her og står hos kilden." };
    const at = Object.fromEntries(b.facts.map((f, i) => [f.id, i + 1])), now = today || new Date().toLocaleDateString("sv-SE");
    const refs = ids => el("span", { class: "ki-refs" }, ids.map(id => [" ", kiSource(b.facts[at[id] - 1], at[id])]));
    const say = (s, tag = "p") => el(tag, {}, kiTag(s.kind), " ", s.text, refs(s.facts));
    const fold = (title, under, ...body) => el("details", {}, el("summary", {}, el("span", {}, el("strong", {}, title), under ? el("span", { class: "ki-when" }, under) : null)), el("div", { class: "ki-in" }, body));
    const part = (title, ...rows) => el("section", {}, el("h3", {}, title), rows);
    const option = o => el("li", {}, el("p", {}, kiTag("forslag"), " ", el("span", { class: "ki-field" }, o.field + ": "), el("strong", {}, o.title), refs(o.facts)),
      el("p", {}, el("strong", {}, "For: "), o.gives), el("p", {}, el("strong", {}, "Mot: "), o.costs));
    const made = b.generated_by.model + " " + b.generated_by.version + ", " + day(b.written_on), old = (Date.parse(now) - Date.parse(b.written_on)) / 864e5 > OLD_DAYS;
    // The short note cannot carry the links, so each line names who it rests on, with the mark and the kind of statement in words.
    const from = ids => " (Kilde: " + [...new Set(ids.map(id => b.facts[at[id] - 1].publisher))].join(", ") + ")", line = s => "[" + KI_STATEMENTS[s.kind] + "] " + s.text + from(s.facts);
    const inShort = ["Oppsummert av KI, " + made + ". [Ikke validert] Fakta er det kilden sier. Analyser og forslag er KI-ens egne." + (old ? " Oppsummeringen er mer enn tre måneder gammel." : ""), line(b.headline), ...b.summary.map(line),
      ...b.decisions.map(d => "[" + KI_STATEMENTS.forslag + "] Dette må dere ta stilling til: " + d.title + " (" + d.when + ")"), ...(b.ideas || []).map(i => "[" + KI_STATEMENTS.forslag + "] Idé: " + i.title + ". " + i.what + from(i.facts)), "Alternativene, endringene og lenker til kildene står på siden."].join("\n");
    return kiBlock("summary", b, { id: "k-ki", about: "for " + name, short: inShort },
      el("h2", {}, b.headline.text), el("p", { class: "ki-under" }, kiTag(b.headline.kind), refs(b.headline.facts)),
      old ? el("p", { class: "note" }, "Oppsummeringen er mer enn tre måneder gammel. Sjekk om noe har skjedd siden.") : null,
      el("div", { class: "ki-top" }, el("div", {}, el("ul", { class: "ki-points" }, b.summary.map(s => say(s, "li"))),
        el("p", { class: "soft" }, "Fakta er det kilden sier. Analyser og forslag er KI-ens egne. Tallene i hakeparentes er lenker til kilden. " + w.figures + " Dere vurderer og bestemmer.")),
        part("Dette må dere ta stilling til", b.decisions.map(d => fold(d.title, d.when, say(d.why), el("p", {}, el("strong", {}, "Alternativer fra ulike fag")), el("ul", { class: "ki-options" }, d.options.map(option)), wayOn ? wayOn(d) : null)))),
      ideas(b.ideas, refs),
      el("div", { class: "ki-parts" },
        part("Dette endrer seg", b.changes.map(c => fold(c.title, c.when + " · " + (c.until && c.until < now ? "datoen er passert" : c.status), say(c.fact), say(c.here)))),
        part("Dette henger sammen", b.patterns.map(p => fold(p.title, null, say(p)))),
        part("Sjekk selv", fold("Dette er KI usikker på", null, el("ul", {}, b.unsure.map(t => el("li", {}, t)))),
          fold("Fakta og kilder (" + number(b.facts.length) + ")", null, el("ol", { class: "ki-facts" }, b.facts.map(f => el("li", {}, f.calculated ? el("strong", {}, "Regnestykke, ikke et tall fra en kilde: ") : null, f.statement, " ", onPortal(f.url) ? link(f.url.slice(1), f.publisher + ": " + f.title) : outside(f.url, f.publisher + ": " + f.title),
            f.from === "build" ? " (" + w.build + ")." : " (lest " + day(f.read_on) + ")", kiExact(f))))), reviewIt())));
  }
  return { draw };
})();
