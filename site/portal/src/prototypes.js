// ---- demos of services that AI agents built (issue #638) ----
// A demo has invented cases and stands in its own folder beside the portal. The page says that it is a demo, who built it and that
// nobody has checked the rules before it gives the link; then how the demo did, what was missing and what a professional must settle.
const DEMO_WARNING = "Demo med oppdiktede saker. Ingen fagperson har kontrollert reglene.";
const DEMO_FROM = { build_basis: "fra byggegrunnlaget for tjenesten", law_and_guides: "fra lover og veiledere" };
const demoMark = d => el("p", {}, el("span", { class: "tag draft" }, "Bygd av KI"), notReviewed(), el("span", { class: "soft" }, "Bygd av KI (" + aiWrote([{ generated_by: d.generated_by, drafted: d.first_built_on }]) + ") " + DEMO_FROM[d.built_from] + ". Beskrivelsen her er skrevet av KI " + day(d.written_on) + "."));
const isDemoPath = path => /^demo\/[a-z0-9-]+\/$/.test(path || "");
const ofTests = r => number(r.passed) + " av " + number(r.of) + " testtilfeller";
function demoNode(d, heading) {
  if (!kiMarked(d) || !isDemoPath(d.path)) return null;   // a demo that does not say how it was made is not shown
  const first = d.first_run, counted = first.passed !== null && first.of !== null;
  return el("section", { class: "group demo", id: "demo", "aria-label": "Prøv en demo" }, el(heading, {}, "Prøv en demo: " + d.title_nb),
    el("p", {}, el("strong", {}, DEMO_WARNING)), demoMark(d),
    el("p", {}, "Demoen består " + ofTests(d.now) + ", sist prøvd " + day(d.now.on) + ". "
      + (counted ? "Første gang besto den " + ofTests(first) + "." : "Hvor mange den besto første gang, er ikke talt.") + (first.gaps === null ? "" : first.gaps ? " KI-en meldte om " + number(first.gaps) + " hull i det den bygde fra." : " KI-en meldte ikke om noen hull.")),
    d.gaps_nb.length ? fold(first.gaps > d.gaps_nb.length ? "Noen av hullene KI-en møtte (" + number(d.gaps_nb.length) + " av " + number(first.gaps) + ")" : "Hull KI-en møtte (" + number(d.gaps_nb.length) + ")", el("ul", { class: "list" }, d.gaps_nb.map(x => el("li", {}, x)))) : null,
    d.open_nb.length ? fold("Dette må en fagperson avgjøre (" + number(d.open_nb.length) + ")", el("ul", { class: "list" }, d.open_nb.map(x => el("li", {}, x)))) : null,
    el("p", { class: "actions not-in-note" }, el("a", { href: d.path }, "Åpne demoen")));
}
// The demos of one service, or null when it has none. A request that is lost is told as that, with a new try.
async function demoBlock(id, heading = "h3") {
  const body = await api("/service-prototypes").catch(error => error && error.failed ? { failed: true } : null);
  if (!body) return null;
  if (body.failed) { const node = notFetched("demoen av tjenesten", async () => { const now = await demoBlock(id, heading); now ? node.replaceWith(now) : node.remove(); }); return node; }
  const shown = body.data.filter(d => d.service_type_id === id).map(d => demoNode(d, heading)).filter(Boolean);
  return shown.length ? el("div", {}, shown) : null;
}
// On the page of the build bases: one line for each service with a demo.
function demoLines(rows) {
  const shown = rows.filter(d => kiMarked(d) && isDemoPath(d.path));
  return shown.length ? el("section", { class: "group" }, el("h2", { class: "small" }, "Tjenester med en demo (" + number(shown.length) + ")"), el("p", {}, el("strong", {}, DEMO_WARNING.replace("Demo med", "Demoer med"))),
    el("p", {}, notReviewed(), el("span", { class: "soft" }, "Bygd av KI (" + aiWrote(shown.map(d => ({ generated_by: d.generated_by, drafted: d.first_built_on }))) + ").")),
    el("ul", { class: "list" }, shown.map(d => el("li", {}, link("service-type/" + enc(d.service_type_id), d.service_type_label), ". Demoen består " + ofTests(d.now) + ". ", el("a", { href: d.path }, "Åpne demoen av " + d.title_nb))))) : null;
}
const demoList = async () => { const body = await api("/service-prototypes").catch(notThere); return body && demoLines(body.data); };
