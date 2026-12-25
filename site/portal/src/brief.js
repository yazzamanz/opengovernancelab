// ---- what a language model has written about one kommune (issue #160), the whole country or one ministry (issue #634): what is going on, what to decide, and what it rests on ----
// The text is written earlier and let into the build through a gate (ogl_publish.kommunebrief); nothing is written here. The box (ki.js) says
// that AI wrote it, and each statement says in words whether it is a fact, an analysis or a proposal. A number after a statement
// leads straight to the source. Nothing in the box changes data: people read, check and decide.
const brief = (() => {
  const OLD_DAYS = 90;
  // Ways to work smarter, which only a ministry's brief has (ogl_publish.ministrybrief). They stand open: what it is, what it gives and what it takes.
  function ideas(rows, refs, proofs) {
    if (!rows || !rows.length) return null;
    return el("section", { class: "ki-ideas" }, el("h3", {}, "Ideer: slik kan KI, digitalisering og enklere regler hjelpe"),
      el("ul", { class: "ki-options" }, rows.map(i => el("li", {}, el("p", {}, kiTag("forslag"), " ", el("strong", {}, i.title), refs(i.facts)), proofs(i.facts, false), el("p", {}, i.what),
        el("p", {}, el("strong", {}, "Hva det gir: "), i.gives), el("p", {}, el("strong", {}, "Hva som må på plass: "), i.needs)))));
  }
  // The council's own decision on the budget could not be read, so the text rests on a proposal or on no budget at all (issue #635). Said beside the text, not only in it.
  const councilUnread = u => !u ? null : "Vi fikk ikke lest kommunestyrets eget vedtak om budsjettet for 2027. " + (u.read ? "KI har i stedet lest " + u.read + (u.dated ? ", datert " + day(u.dated) : "") + ". Det som står om budsjettet her, er forslag, og kan være endret." : "KI har heller ikke lest noe forslag til budsjett for 2027.");
  function draw(b, name, today, wayOn, sheets = [], words) {   // wayOn(decision) gives the way from a decision to its workbench; sheets are the comparisons there are for this kommune; words, what the page says of where its figures are from
    if (!kiMarked(b)) return null;   // the box draws nothing either; asked first, since the rest reads the row
    const w = words || { build: "tall siden henter fra SSB", figures: "Andre tall enn SSBs er fortalt med ord her og står hos kilden." };
    const at = Object.fromEntries(b.facts.map((f, i) => [f.id, i + 1])), now = today || new Date().toLocaleDateString("sv-SE");
    const refs = ids => el("span", { class: "ki-refs" }, ids.map(id => [" ", kiSource(b.facts[at[id] - 1], at[id])]));
    // What each claim rests on (issue #583): open inside the parts the reader has unfolded, one press away in the short summary.
    const proofs = (ids, open) => kiProofs(ids.map(id => [b.facts[at[id] - 1], null]), open);
    const say = (s, tag = "p", open = true) => el(tag === "p" ? "div" : tag, { class: tag === "p" ? "ki-say" : null }, kiTag(s.kind), " ", s.text, refs(s.facts), proofs(s.facts, open));
    const fold = (title, under, ...body) => el("details", {}, el("summary", {}, el("span", {}, el("strong", {}, title), under ? el("span", { class: "ki-when" }, under) : null)), el("div", { class: "ki-in" }, body));
    const part = (title, ...rows) => el("section", {}, el("h3", {}, title), rows);
    const option = o => el("li", {}, el("p", {}, kiTag("forslag"), " ", el("span", { class: "ki-field" }, o.field + ": "), el("strong", {}, o.title), refs(o.facts)), proofs(o.facts, false),
      el("p", {}, el("strong", {}, "For: "), o.gives), el("p", {}, el("strong", {}, "Mot: "), o.costs));
    const made = b.generated_by.model + " " + b.generated_by.version + ", " + day(b.written_on), old = (Date.parse(now) - Date.parse(b.written_on)) / 864e5 > OLD_DAYS;
    // The short note cannot carry the links, so each line names who it rests on, with the mark and the kind of statement in words.
    const from = ids => " (Kilde: " + [...new Set(ids.map(id => b.facts[at[id] - 1].publisher))].join(", ") + ")", line = s => "[" + KI_STATEMENTS[s.kind] + "] " + s.text + from(s.facts);
    const inShort = ["Oppsummert av KI, " + made + ". [Ikke validert] «Gjengitt av KI» er det kilden sier, med KI-ens ord. Analyser og forslag er KI-ens egne." + (old ? " Oppsummeringen er mer enn tre måneder gammel." : "") + (b.council_unread ? " " + councilUnread(b.council_unread) : ""), line(b.headline), ...b.summary.map(line),
      ...mattersOf(b.decisions, sheets).map(m => "[" + KI_STATEMENTS.forslag + "] Dette må dere ta stilling til: " + m.title + (m.decision ? " (" + m.decision.when + ")" : "")), ...(b.ideas || []).map(i => "[" + KI_STATEMENTS.forslag + "] Idé: " + i.title + ". " + i.what + from(i.facts)), "Alternativene, endringene og lenker til kildene står på siden."].join("\n");
    return kiBlock("summary", b, { id: "k-ki", about: "for " + name, short: inShort },
      el("h2", {}, b.headline.text), el("p", { class: "ki-under" }, kiTag(b.headline.kind), refs(b.headline.facts)), proofs(b.headline.facts, false),
      b.council_unread ? el("p", { class: "note", id: "k-ki-vedtak" }, councilUnread(b.council_unread)) : null,
      old ? el("p", { class: "note" }, "Oppsummeringen er mer enn tre måneder gammel. Sjekk om noe har skjedd siden.") : null,
      el("div", { class: "ki-top" }, el("div", {}, el("ul", { class: "ki-points" }, b.summary.map(s => say(s, "li", false))),
        el("p", { class: "soft" }, "«Gjengitt av KI» er det kilden sier, med KI-ens ord. Analyser og forslag er KI-ens egne. Tallene i hakeparentes er lenker til kilden. " + w.figures + " Et sitat viser hva kilden sier, noen ganger bare om en del av påstanden. Det viser ikke at KI har forstått kilden riktig. Dere vurderer og bestemmer.")),
        part("Dette må dere ta stilling til", mattersOf(b.decisions, sheets).map(m => m.sheet ? el("div", { class: "ki-matter" }, fold(m.title, "Valgene er satt opp side om side", sheetMatterIn(m.sheet)), sheetWays(m.sheet)) : (d => fold(d.title, d.when, say(d.why), el("p", {}, el("strong", {}, "Alternativer fra ulike fag")), el("ul", { class: "ki-options" }, d.options.map(option)), wayOn ? wayOn(d) : null))(m.decision)))),
      ideas(b.ideas, refs, proofs),
      el("div", { class: "ki-parts" },
        part("Dette endrer seg", b.changes.map(c => fold(c.title, c.when + " · " + (c.until && c.until < now ? "datoen er passert" : c.status), say(c.fact), say(c.here)))),
        part("Dette henger sammen", b.patterns.map(p => fold(p.title, null, say(p)))),
        part("Sjekk selv", fold("Dette er KI usikker på", null, el("ul", {}, b.unsure.map(t => el("li", {}, t)))),
          fold("Kildene (" + number(b.facts.length) + ")", null, el("ol", { class: "ki-facts" }, b.facts.map(f => el("li", {}, f.calculated ? el("strong", {}, "Regnestykke, ikke et tall fra en kilde: ") : null, f.statement, " ", onPortal(f.url) ? link(f.url.slice(1), f.publisher + ": " + f.title) : outside(f.url, f.publisher + ": " + f.title),
            (f.sections || []).length ? [" · ", link("section/" + enc(f.sections[0].section_id), "se paragrafen her")] : null, f.from === "build" ? " (" + w.build + ")." : " (lest " + day(f.read_on) + ")", kiExact(f))))), reviewIt())));
  }
  return { draw };
})();
