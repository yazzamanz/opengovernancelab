// ---- how often the graph is right, counted on a drawn sample (issue #198) ------------------------------------------
// Every figure is "k of n" over rows that stand on the page. The count is an AI session's draft, and the page says so
// beside the figures. A share is never shown without its counts and its interval.
const accuracyPercent = share => (100 * share).toLocaleString("nb-NO", { maximumFractionDigits: 0 });
function accuracyStat(label, f, sub) {
  return el("li", { class: "stat" }, el("div", { class: "label" }, label), el("div", { class: "figure" }, number(f.hits) + " av " + number(f.of)),
    el("div", { class: "sub" }, sub), f.share === null ? null : el("div", { class: "sub" }, accuracyPercent(f.share) + " prosent. Med så få tilfeller kan den virkelige andelen ligge mellom " + accuracyPercent(f.low) + " og " + accuracyPercent(f.high) + " prosent."));
}
// Why only one side has a reference, by the verdict of the second reading and its cause.
const ACCURACY_WHY = {
  "graph_wrong/link_in_the_source": "Grafen tok feil. Lovdatas egen lenke går til denne paragrafen, men teksten viser til en annen.",
  "graph_missed/link_in_the_source": "Grafen manglet henvisningen. Lovdatas egen lenke går til en annen lov enn den teksten viser til.",
  "graph_missed/outside_sections": "Grafen manglet henvisningen. Den står utenfor paragrafene, i innledningen eller i merknadene.",
  graph_wrong: "Grafen tok feil: teksten viser ikke hit.", graph_missed: "Grafen manglet henvisningen.",
  reader_missed: "Tellingen overså henvisningen.", reader_wrong: "Tellingen tok feil: teksten viser ikke hit.", outside: "Henvisningen er av et slag tellingen ikke tar med.",
};
// The count stands as it was made. What has been mended since is told by the issues, so that this page does not grow untrue.
const accuracySince = issues => el("p", {}, el("strong", {}, "Slik var det da vi målte. "), "Feil vi fant, rettes etter hvert, og tallene regnes ikke om av den grunn: et nytt tall krever et nytt utvalg, siden rettingen bygger på feilene i dette. Følg rettingen i ",
  issues.flatMap((n, i) => [i ? " og " : "", el("a", { href: ISSUES + n, rel: "noopener" }, "sak " + n)]), " på GitHub.");
const accuracyWhy = r => ACCURACY_WHY[r.verdict + "/" + r.cause] || ACCURACY_WHY[r.verdict] || "";
const accuracyPlace = r => [r.document_in_build ? link("document/" + enc(r.document_id), r.document_title) : r.document_title,
  r.from_section_id ? [", ", link("section/" + enc(r.from_section_id), sectionName(r.from_section_number))] : r.place === "header" ? ", oppgitt som hjemmel øverst i dokumentet" : r.place === "outside" ? ", utenfor paragrafene" : ""];
const accuracySection = s => s.in_build ? link("section/" + enc(s.id), s.document_title + " " + sectionName(s.number)) : s.document_title + " " + sectionName(s.number);
const ACCURACY_OUTCOME = { right: "Lander på en paragraf skjemaet oppgir", wrong: "Lander feil", missed: "Paragrafen finnes, men lenken går bare til dokumentet",
  right_document: "Skjemaet oppgir hele loven eller forskriften, og lenken går dit", not_in_the_packs: "Det skjemaet oppgir, er ikke i dataene våre", unsure: "Kan ikke avgjøres" };
function accuracyLink(r) {
  return el("li", {}, el("strong", {}, r.form), el("div", {}, "Oppgitt: " + [r.title_as_written, /^https?:/.test(r.reference_as_written || "") ? null : r.reference_as_written].filter(Boolean).join(", ")),
    el("div", { class: "soft" }, r.landed_number ? "Lander på " + sectionName(r.landed_number) + "." : r.landed_document ? "Lander på dokumentet." : "Lander ikke.",
      r.not_covered && r.not_covered.length ? " Ingen lenke for " + r.not_covered.map(sectionName).join(", ") + "." : ""));
}
async function accuracyView() {
  const movedOn = pageWatch();
  const body = await api("/accuracy"), { figures: f, sections, links, about } = body.data;
  if (movedOn()) return;
  visit("Hvor godt treffer lovgrafen?");
  const all = sections.flatMap(s => s.references.map(r => ({ ...r, target: s }))), differ = all.filter(r => r.found_by !== "both"), counted = sections.map(s => s.both + s.only_count);
  const total = counted.reduce((a, b) => a + b, 0), top = sections[counted.indexOf(Math.max(...counted))], none = sections.filter(s => !s.both && !s.only_count).length;
  const same = ["precision", "found"].every(k => f["uc1_" + k].hits === f["uc1_" + k + "_first"].hits && f["uc1_" + k].of === f["uc1_" + k + "_first"].of);
  const dates = (about.measured || {}).pack_dates || {};
  const outcome = key => links.filter(r => r.outcome === key);
  const cell = (text, name) => el("td", { "data-label": name }, number(text));
  show(trailBar(), el("p", { class: "overline" }, "Om dataene"), el("h1", { class: "small" }, "Hvor godt treffer lovgrafen?"),
    el("p", { class: "lead" }, "Vi har trukket et utvalg, lest kilden og sammenlignet med det lovgrafen svarer. Tallene står som de ble målt, også der grafen tar feil."),
    el("p", {}, notReviewed(), " Tellingen er gjort av en KI-økt (" + about.generated_by.agent + ", modell " + about.generated_by.model + ") " + day(about.measured_on) + ". Ingen person og ingen jurist har kontrollert den."),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Hva viser til en paragraf?"),
      el("p", {}, "KI-økten leste " + number(sections.reduce((n, s) => n + s.places_read, 0)) + " steder i lover og forskrifter for " + number(sections.length) + " paragrafer, og fant " + number(total) + " henvisninger."),
      el("ul", { class: "stats" },
        accuracyStat("Riktige henvisninger", f.uc1_precision, "av dem grafen har"),
        accuracyStat("Henvisninger grafen fant", f.uc1_found, "av dem som er der")),
      el("p", {}, number(top.both + top.only_count) + " av de " + number(total) + " henvisningene gjelder én paragraf, ", accuracySection(top), ". " + (none ? "For " + number(none) + " av paragrafene fant tellingen ingen henvisninger." : "")),
      el("p", {}, same ? "Alle forskjeller ble lest en gang til. Det endret ingen av tallene." : "Alle forskjeller ble lest en gang til. Før det var tallene " + f.uc1_precision_first.hits + " av " + f.uc1_precision_first.of + " og " + f.uc1_found_first.hits + " av " + f.uc1_found_first.of + "."),
      el("table", { class: "counted" }, el("caption", {}, "Henvisninger per paragraf i utvalget"),
        el("thead", {}, el("tr", {}, ["Paragraf", "Steder lest", "Funnet av begge", "Bare av tellingen", "Bare av grafen"].map(h => el("th", { scope: "col" }, h)))),
        el("tbody", {}, sections.map(s => el("tr", {}, el("th", { scope: "row" }, accuracySection(s)), cell(s.places_read, "Steder lest"), cell(s.both, "Funnet av begge"), cell(s.only_count, "Bare av tellingen"), cell(s.only_graph, "Bare av grafen"))))),
      el("h3", {}, "Der tellingen og grafen er uenige (" + number(differ.length) + ")"),
      el("ul", { class: "list" }, differ.map(r => el("li", {}, accuracyPlace(r), r.found_by === "graph" ? " står i grafen som henvisning til " : " viser til ", accuracySection(r.target), el("div", { class: "soft" }, r.found_by === "unsure" ? "Kan ikke avgjøres. Holdt utenfor tallene." : accuracyWhy(r))))),
      accuracySince([312, 313]),
      el("details", { class: "fold" }, el("summary", {}, "Vis henvisningene begge fant (" + number(all.length - differ.length) + ")"),
        el("ul", { class: "list" }, all.filter(r => r.found_by === "both").map(r => el("li", {}, accuracyPlace(r), " viser til ", accuracySection(r.target)))))),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Lander skjemaenes lovhjemler riktig?"),
      el("p", {}, "Vi trakk " + number(links.length) + " av " + number(about.links_in_the_frame) + " lovhjemler som skjemaer i Oppgaveregisteret oppgir, og leste hva hver av dem viser til."),
      el("ul", { class: "stats" },
        accuracyStat("Riktig paragraf", f.uc5_precision, "av lenkene som går til en paragraf"),
        accuracyStat("Lenker som når paragrafen", f.uc5_found, "av hjemlene som oppgir en paragraf vi har"),
        accuracyStat("Alle paragrafene med", f.uc5_whole_statement, "av hjemlene som oppgir flere paragrafer")),
      el("p", {}, "Et skjema som oppgir flere paragrafer, har én lenke for hver. Oppga skjemaet «§ 7-5-10 til § 7-5-12», fikk bare den første og den siste en lenke da vi målte."),
      accuracySince([314]),
      Object.keys(ACCURACY_OUTCOME).filter(key => outcome(key).length).map(key => el("details", key === "missed" || key === "wrong" ? { class: "fold", open: "" } : { class: "fold" },
        el("summary", {}, ACCURACY_OUTCOME[key] + " (" + number(outcome(key).length) + ")"), el("ul", { class: "list" }, outcome(key).map(accuracyLink))))),
    caveats(body),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Slik er det målt"),
      el("ul", {}, el("li", {}, "Ifølge KI-økten som telte, ble reglene skrevet ned før utvalget ble trukket, og svarene lagret før grafens svar ble åpnet."),
        el("li", {}, "Paragrafene er trukket blant " + number(about.sections_in_the_frame) + " lovparagrafer, i en rekkefølge ingen har valgt."),
        el("li", {}, "Målt på lovene per " + day(dates.laws) + " og forskriftene per " + day(dates.regulations) + ", med koden i versjon ", el("code", {}, (about.measured || {}).code || "ukjent"), "."),
        el("li", {}, "Måten å vise tallene på er hentet fra ", el("a", { href: "https://github.com/FinnurO/regel-ide", rel: "noopener" }, "regel-ide"), ".")),
      el("p", {}, el("a", { href: REPO + "/tree/main/core/ontology/lab/graph_accuracy_test", rel: "noopener" }, "Les reglene, utvalget og svarene på GitHub"), " (på engelsk).")));
  foot(body);
}

