// ---- what a language model has written about one kommune (issue #160): what is going on, what to decide, and what it rests on ----
// The text is written earlier and let into the build through a gate (ogl_publish.kommunebrief); nothing is written here. The box says
// that AI wrote it, and each statement says in words whether it is a fact, an analysis or a proposal. A number after a statement
// leads straight to the source. Nothing in the box changes data: people read, check and decide.
const brief = (() => {
  const KIND = { fakta: "Fakta", analyse: "Analyse fra KI", forslag: "Forslag fra KI" };
  const OLD_DAYS = 90;
  const kindTag = kind => el("span", { class: "tag ki-kind ki-" + kind }, KIND[kind]);
  function draw(b, name, today, wayOn) {   // wayOn(decision) gives the way from a decision to its workbench
    const at = Object.fromEntries(b.facts.map((f, i) => [f.id, i + 1])), now = today || new Date().toLocaleDateString("sv-SE");
    const refs = ids => el("span", { class: "ki-refs" }, ids.map(id => { const f = b.facts[at[id] - 1];
      const note = linkNote(f.url), mark = "[" + at[id] + "]", names = "Kilde " + at[id] + ": " + f.publisher + ", " + f.title;   // a dead one is no link (issue #424)
      return [" ", note && !note.link ? el("span", { title: names + ". " + note.words }, mark) : el("a", { href: whole(f.url), rel: "noopener", title: f.statement, "aria-label": names }, mark)]; }));
    const say = (s, tag = "p") => el(tag, {}, kindTag(s.kind), " ", s.text, refs(s.facts));
    const fold = (title, under, ...body) => el("details", {}, el("summary", {}, el("span", {}, el("strong", {}, title), under ? el("span", { class: "ki-when" }, under) : null)), el("div", { class: "ki-in" }, body));
    const part = (title, ...rows) => el("section", {}, el("h3", {}, title), rows);
    const option = o => el("li", {}, el("p", {}, kindTag("forslag"), " ", el("span", { class: "ki-field" }, o.field + ": "), el("strong", {}, o.title), refs(o.facts)),
      el("p", {}, el("strong", {}, "For: "), o.gives), el("p", {}, el("strong", {}, "Mot: "), o.costs));
    const made = b.generated_by.model + " " + b.generated_by.version + ", " + day(b.written_on), old = (Date.parse(now) - Date.parse(b.written_on)) / 864e5 > OLD_DAYS;
    // The short note cannot carry the links, so each line names who it rests on, with the mark and the kind of statement in words.
    const from = ids => " (Kilde: " + [...new Set(ids.map(id => b.facts[at[id] - 1].publisher))].join(", ") + ")", line = s => "[" + KIND[s.kind] + "] " + s.text + from(s.facts);
    const inShort = ["Oppsummert av KI, " + made + ". [Ikke validert] Fakta er det kilden sier. Analyser og forslag er KI-ens egne." + (old ? " Oppsummeringen er mer enn tre måneder gammel." : ""), line(b.headline), ...b.summary.map(line),
      ...b.decisions.map(d => "[" + KIND.forslag + "] Dette må dere ta stilling til: " + d.title + " (" + d.when + ")"), "Alternativene, endringene og lenker til kildene står på siden."].join("\n");
    return el("section", { class: "ki", "data-short": inShort, id: "k-ki", tabindex: "-1", "aria-label": "Oppsummert av KI for " + name },
      el("p", { class: "ki-head" }, el("strong", {}, "Oppsummert av KI"), " ", el("span", {}, made), " ", notReviewed()),
      el("div", { class: "ki-body" },
        el("h2", {}, b.headline.text), el("p", { class: "ki-under" }, kindTag(b.headline.kind), refs(b.headline.facts)),
        old ? el("p", { class: "note" }, "Oppsummeringen er mer enn tre måneder gammel. Sjekk om noe har skjedd siden.") : null,
        el("div", { class: "ki-top" }, el("div", {}, el("ul", { class: "ki-points" }, b.summary.map(s => say(s, "li"))),
          el("p", { class: "soft" }, "Fakta er det kilden sier. Analyser og forslag er KI-ens egne. Tallene i hakeparentes er lenker til kilden. Andre tall enn SSBs er fortalt med ord her og står hos kilden. Dere vurderer og bestemmer.")),
          part("Dette må dere ta stilling til", b.decisions.map(d => fold(d.title, d.when, say(d.why), el("p", {}, el("strong", {}, "Alternativer fra ulike fag")), el("ul", { class: "ki-options" }, d.options.map(option)), wayOn ? wayOn(d) : null)))),
        el("div", { class: "ki-parts" },
          part("Dette endrer seg", b.changes.map(c => fold(c.title, c.when + " · " + (c.until && c.until < now ? "datoen er passert" : c.status), say(c.fact), say(c.here)))),
          part("Dette henger sammen", b.patterns.map(p => fold(p.title, null, say(p)))),
          part("Sjekk selv", fold("Dette er KI usikker på", null, el("ul", {}, b.unsure.map(t => el("li", {}, t)))),
            fold("Fakta og kilder (" + number(b.facts.length) + ")", null, el("ol", { class: "ki-facts" }, b.facts.map(f => el("li", {}, f.statement, " ", outside(f.url, f.publisher + ": " + f.title),
              f.from === "build" ? " (tall siden henter fra SSB)" : " (lest " + day(f.read_on) + ")")))), reviewIt())),
        el("p", { class: "ki-foot soft" }, b.mark)));
  }
  return { draw };
})();
