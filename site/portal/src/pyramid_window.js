// ---- the window over one point in the pyramid (issue #711) ------------------------------------------------------------------
// What the window in Utforsk (explore.js) shows of a law, a regulation, a guidance document, a service or a form: what it is,
// what AI has written or found about it, what it hangs together with, and where every part comes from. The facts are those
// the pyramid already holds. The AI part is asked for when the window opens, from the build's own answers, and nothing is
// written while someone reads. It is drawn by the same functions as on the other pages, so the marks are the same (rule 4),
// and where the build holds no AI text about the point, the window says so.
const pyramidWindow = (() => {
  const NONE = { law: "loven", forskrift: "forskriften", guidance: "dokumentet", service: "tjenesten", form: "skjemaet" };
  const few = (rows, one, most = 5) => [el("ul", {}, rows.slice(0, rows.length === most + 1 ? rows.length : most).map(one)), rows.length > most + 1 ? el("details", { class: "more" }, el("summary", {}, "Vis de " + number(rows.length - most) + " andre"), el("ul", {}, rows.slice(most).map(one))) : null];
  // Sections AI found that the first program did not (the list "more duties"), in the section's own words.
  function dutiesByAi(rows, n) {
    const found = rows.filter(byModel);
    return found.length ? el("section", { class: "group" }, el("h3", {}, `Paragrafer som kan legge en plikt på kommunen (${number(found.length)}) `, notReviewed()),
      el("p", {}, el("span", { class: "tag draft merke-ki" }, "Funnet av KI"), " Ordene i anførselstegn er paragrafens egne. At de gir kommunen en plikt, er KIs lesning."),
      few(found, r => el("li", {}, link("section/" + enc(r.section_id), sectionLabel(r.section_number, r.section_title)), ": ", moreWords(r).map((w, i) => [i ? " " : "", "«" + w + "»"]), moreRemarks(r) ? el("span", { class: "soft" }, " (" + moreRemarks(r) + ")") : null), 4),
      el("p", { class: "soft" }, [...new Set(found.map(modelsOf))].join(". ") + ". ", link("duties-doc/" + enc(n.id), "Se alle paragrafene som er funnet"))) : null;
  }
  // Services AI wrote and tied to the document.
  const servicesByAi = (n, under) => under.length ? el("section", { class: "group" }, el("h3", {}, `Tjenester KI har koblet hit (${number(under.length)}) `, notReviewed()),
    few(under, s => el("li", {}, link("service-type/" + enc(s.id), s.name))), el("p", { class: "soft" }, "Utkast skrevet av KI (" + aiWrote(under) + "). Hver tjeneste viser paragrafene den bygger på.")) : null;
  // The sections a circular asks something under, in each law it names. The counts belong to the section's own page, since several circulars can stand under one section.
  function askedBy(n, laws, answers) {
    const own = n.id.split(":").pop();
    const parts = laws.map((law, i) => [law, ((answers[i] && answers[i].data) || []).filter(r => r.circulars.some(c => c.circular_id === own))]).filter(([, rows]) => rows.length);
    return parts.length ? el("section", { class: "group" }, el("h3", {}, "Paragrafer der KI har funnet krav til kommunen i dokumentet ", notReviewed()),
      parts.map(([law, rows]) => [el("p", {}, link("document/" + enc(law.id), law.name), ":"), few(rows, r => el("li", {}, link("section/" + enc(r.section_id), sectionLabel(r.section_number, r.section_title))))]),
      el("p", { class: "soft" }, readByModels([n]) + "Ingen jurist har kontrollert det. Kravene står på siden til hver paragraf, med dokumentets egne ord.")) : null;
  }
  // The circulars and guides AI read for the counts above, each with the way to it.
  const readDocuments = rows => { const read = [...new Map(rows.flatMap(r => r.circulars).map(c => [c.circular_id, c])).values()];
    return el("p", {}, "KI har lest: ", read.map((c, i) => [i ? " · " : "", outside(c.publisher_url, c.circular_number || c.circular_id)])); };
  // Every part the build holds for the point, as [node]. A request that did not get through throws, and the window says that and not that there is nothing.
  async function byAi(n, up, down) {
    if (n.t === "law" || n.t === "forskrift") {
      const at = "/documents/" + enc(n.id), [duties, asked] = await Promise.all([all(at + "/more-duties").catch(notThere), api(at + "/circular-requirements").catch(notThere)]);
      return [asked && asked.data.length ? el("div", {}, askedSections(asked), readDocuments(asked.data)) : null, duties ? dutiesByAi(duties.data, n) : null, servicesByAi(n, down.filter(s => s.t === "service" && s.unreviewed))].filter(Boolean);
    }
    if (n.t === "service") {
      const t = (await api("/service-types/" + enc(n.id))).data;
      return [t.description ? el("div", {}, el("h3", {}, "Hva tjenesten er"), typeDescription(t.description)) : null, t.reasoning ? reasoningBlock(t) : null].filter(Boolean);
    }
    if (n.t === "guidance" && n.tied_by_ai) {
      const laws = up.filter(o => o.t === "law" || o.t === "forskrift"), answers = await Promise.all(laws.map(o => api("/documents/" + enc(o.id) + "/circular-requirements").catch(notThere)));
      return [askedBy(n, laws, answers)].filter(Boolean);
    }
    return [];
  }
  // The part that is filled when the answers are here.
  function aiPart(n, up, down, who) {
    const inside = el("div", {}, el("p", { class: "xnote", role: "status" }, "Henter …"));
    const fill = () => byAi(n, up, down).then(parts => inside.replaceChildren(...(parts.length ? parts : [el("p", {}, "Vi har ingen " + (who ? "annen " : "") + "KI-analyse av " + NONE[n.t] + " ennå.")]))).catch(() => inside.replaceChildren(notFetched("KI-analysen", fill)));
    fill();
    return el("section", { class: "xai", "aria-labelledby": "xp-wai" }, el("h2", { id: "xp-wai" }, "Hva KI har funnet"), who || null, inside);
  }
  return { aiPart };
})();
