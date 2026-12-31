// ---- what is about to change in laws and central regulations, by date (issue #568) ----
// The list is Lovdata's own notes and headers. Three things are kept apart in words: what Lovdata and the amending act say, that a section may put a
// duty on a kommune (a draft nobody has validated), and what a language model has written about the change, which stands in the KI block (ki.js).
// An entry is one act's changes in one document from one day. The act's own words are fetched when the reader opens them.
const coming = (() => {
  const ADDRESS = "kommende-endringer", SCOPES = { kommune: "mulige kommuneplikter", fylkeskommune: "mulige plikter for fylkeskommunen", alle: "alle endringer" };
  const CHANGE = { change: "endres", add: "er ny", repeal: "oppheves", heading: "får ny overskrift", starts: "begynner å gjelde", starts_in_part: "får flere deler som begynner å gjelde", ends: "slutter å gjelde", amending_act: "endrer andre lover eller forskrifter" };
  const today = () => new Date().toLocaleDateString("sv-SE");
  const inWords = date => { const [y, m, d] = date.split("-").map(Number); return d + ". " + MONTH_NAMES[m - 1] + " " + y; };
  const nameOf = e => docName(e.title, e.short_title), idOf = e => "ke-" + [e.document_id, e.act_id || "hode", e.date || "uten-dato"].join("-").replace(/[^A-Za-z0-9-]/g, "-");
  const hrefOf = id => String(id).replace(/^law:/, "lov/").replace(/^forskrift:/, "forskrift/"), act = e => announced(hrefOf(e.act_id), changeWords(e.kind, hrefOf(e.act_id)));
  const scopeOf = on => SCOPES[on] ? on : "kommune", titled = p => p.number ? sectionName(p.number) : p.part || "Dokumentet";
  // What a reader's words are held against in this view: the name of the law or regulation (issue #1003). Every word must be there, in any order,
  // also as part of a longer word, so that «alkohol» finds alkoholforskriften.
  const wordsOf = q => String(q || "").toLowerCase().split(/\s+/).filter(Boolean);
  const named = (e, q) => { const name = [e.title, e.short_title].filter(Boolean).join("\n").toLowerCase(); return wordsOf(q).every(w => name.includes(w)); };
  // Hides the cards the words do not leave, and a day with no card left. Returns how many cards are shown.
  function narrow(cards, q) {
    for (const c of cards) c.node.hidden = !named(c.e, q);
    for (const box of new Set(cards.map(c => c.box))) box.hidden = !cards.some(c => c.box === box && !c.node.hidden);
    return cards.filter(c => !c.node.hidden).length;
  }
  const touches = (p, scope) => Boolean(p.duty) && (scope === "alle" || p.duty_levels.includes(scope));

  function partLine(p) {
    const what = ["header", "document"].includes(p.stands_under) ? "Hele dokumentet" : titled(p), name = p.section_title && !what.includes(p.section_title) ? " " + p.section_title : "";
    return el("li", {}, p.section_id ? link("section/" + enc(p.section_id), what + name) : what + name, " " + CHANGE[p.change],
      p.timing === "effect" ? " (Lovdata skriver at endringen har virkning fra denne datoen, ikke at den er i kraft)" : "",
      p.change === "starts_in_part" ? " (hodet sier ikke hvilke)" : "",
      p.change_itself ? ". Lovdata skriver at endringen selv er " + (p.change_itself === "repealed" ? "opphevet" : "endret") : "", ".",
      p.duty === "within" ? el("span", { class: "soft" }, " Her står " + number(p.duty_sections.length) + (p.duty_sections.length === 1 ? " paragraf" : " paragrafer") + " som kan gi en plikt.") : null);
  }
  // Lovdata's note and the act's own words, for the parts of one entry. Fetched the first time the reader opens them.
  function words(e, scope) {
    const inside = el("div", { class: "coming-words" }), box = el("details", {}, el("summary", {}, "Se de nye ordene og Lovdatas note"), inside);
    let asked = false;
    const fetchWords = async () => {
      inside.replaceChildren(el("p", { class: "soft", role: "status" }, "Henter …"));
      try {
        const found = (await api("/documents/" + enc(e.document_id) + "/coming-changes")).data.find(x => x.act_id === e.act_id && x.date === e.date);
        const parts = found ? found.parts.slice().sort((x, y) => touches(y, scope) - touches(x, scope)) : [];
        inside.replaceChildren(...parts.map(p => el("section", {}, el("h4", {}, titled(p)), el("p", { class: "soft" }, "Lovdata skriver: «" + p.note + "»"),
          p.wording.length ? p.wording.map(w => el("blockquote", {}, el("p", {}, el("strong", {}, w.says)), w.words.map(line => el("p", {}, line))))
            : e.act_id && ["change", "add"].includes(p.change) ? el("p", {}, "Vi fant ikke de nye ordene for denne delen. Les dem i endringen hos Lovdata.") : null,
          p.wording_cut ? el("p", { class: "soft" }, "Teksten er lang og er kuttet her.") : null)),
          parts.some(p => p.wording_by === "heading") ? el("p", { class: "soft" }, "Et program har koblet ordene til paragrafene ut fra linjen som innleder hver endring.") : "");
      } catch (error) { asked = false; inside.replaceChildren(notFetched("de nye ordene", fetchWords)); }
    };
    box.addEventListener("toggle", () => { if (box.open && !asked) { asked = true; fetchWords(); } });
    return box;
  }
  const clarify = t => t.clarify.length ? el("details", {}, el("summary", {}, el("span", {}, kiTag("forslag"), " ", el("strong", {}, "Dette bør avklares (" + t.clarify.length + ")"))), el("ul", {}, t.clarify.map(c => el("li", {}, c)))) : null;
  // Within a day the entries with most sections that may give a duty stand first: a count, and the page says so.
  const weight = (e, scope) => e.parts.reduce((n, p) => n + (touches(p, scope) && p.duty !== "within" ? 1 : 0), 0);
  const byWeight = (rows, scope) => scope === "alle" ? rows : rows.map((e, i) => [e, i]).sort(([x, i], [y, j]) => (x.date || "9999").localeCompare(y.date || "9999") || weight(y, scope) - weight(x, scope) || i - j).map(([e]) => e);
  function card(e, scope, chosen) {
    const mine = e.parts.filter(p => touches(p, scope)), rest = e.parts.filter(p => !mine.includes(p)), own = !e.act_id, t = scope === "fylkeskommune" ? null : e.text;
    const first = mine.length ? mine : rest.slice(0, 6), more = mine.length ? rest : rest.slice(6);
    return el("article", { class: "coming", id: idOf(e), tabindex: "-1" }, el("h3", {}, link("document/" + enc(e.document_id), nameOf(e))),
      el("p", { class: "soft" }, e.act_id && e.act_id !== e.document_id ? ["Endres ved ", act(e), ". "] : own ? "Datoen står i dokumentets eget hode. " : "Endringen står i dokumentet selv. ",
        e.eli ? outside(e.eli, "Les " + (e.kind === "law" ? "loven" : "forskriften") + " hos Lovdata") : null),
      e.date && e.date <= today() ? el("p", {}, el("span", { class: "tag ok" }, "Datoen er passert")) : null,
      mine.length ? el("p", {}, el("strong", {}, "Berører paragrafer som kan gi " + (scope === "fylkeskommune" ? "fylkeskommunen" : "kommunen") + " en plikt "), notReviewed()) : null,
      el("ul", { class: "coming-parts" }, first.map(p => partLine(p))),
      more.length ? el("details", {}, el("summary", {}, (mine.length ? "Andre deler som endres (" : "Vis flere deler (") + number(more.length) + ")"), el("ul", { class: "coming-parts" }, more.map(p => partLine(p)))) : null,
      t ? kiBlock("summary", t, { about: "om endringen i " + nameOf(e) }, el("h4", {}, t.title), el("p", {}, kiTag("analyse"), " ", t.what), el("p", { class: "ki-refs" }, "Bygger på: ", groundsOf(e, 4)), clarify(t),
        chosen.includes(e) ? el("p", {}, jumpTo("ke-valg-" + idOf(e), "Se ulike veier KI foreslår")) : null) : null,
      own ? null : words(e, scope), consequence.ofChange(e.parts.map(p => p.section_id).filter(Boolean)));
  }
  // What a text rests on, where the reader can check it: the sections that change, and the act that changes them or the document's own page at Lovdata.
  function groundsOf(e, most) {
    const parts = e.parts.filter(p => p.section_id), first = parts.filter(p => p.duty).concat(parts.filter(p => !p.duty)).slice(0, most);
    return [first.map(p => [link("section/" + enc(p.section_id), titled(p)), " · "]), e.act_id && e.act_id !== e.document_id ? act(e) : e.eli ? outside(e.eli, "teksten hos Lovdata") : link("document/" + enc(e.document_id), "teksten")];
  }
  const jumpTo = (id, words) => { const b = el("button", { type: "button", class: "not-in-note" }, words);
    b.addEventListener("click", () => { const to = document.getElementById(id); if (to) { to.open = true; to.scrollIntoView(); to.querySelector("summary").focus({ preventScroll: true }); } }); return b; };
  // The way from a statement to the change it rests on: the entry further down, where the section, the act and Lovdata are linked.
  function toCard(e, among = []) {
    const same = among.some(x => x !== e && x.document_id === e.document_id && x.date === e.date), by = same && e.act_id ? " (" + changeWords(e.kind, hrefOf(e.act_id)) + ")" : "";
    const a = link(ADDRESS + "/kommune/" + enc(e.document_id) + "/" + enc(e.date || ""), nameOf(e) + by + (e.date ? ", " + day(e.date) : ""));
    a.addEventListener("click", event => { const to = document.getElementById(idOf(e)); if (to && !event.ctrlKey && !event.metaKey) { event.preventDefault(); to.scrollIntoView(); to.focus({ preventScroll: true }); } });
    return a;
  }
  // One frame for what the model sees across the changes. A frame names one model and one day, so only texts with that mark stand in it.
  function overview(rows, patterns) {
    const byText = new Map(rows.filter(e => e.text).map(e => [e.text.id, e])), lead = patterns[0] || (rows.find(e => e.text) || {}).text;
    if (!lead) return { node: null, chosen: [] };
    const same = t => t.written_on === lead.written_on && JSON.stringify(t.generated_by) === JSON.stringify(lead.generated_by);
    const seen = patterns.filter(p => same(p) && p.briefs.every(b => byText.has(b))), chosen = rows.filter(e => e.text && e.text.choice && same(e.text));
    if (!seen.length && !chosen.length) return { node: null, chosen: [] };
    const node = kiBlock("summary", lead, { id: "ke-ki", about: "om endringene samlet" }, el("h2", {}, "Dette bør kommunen ta stilling til"),
      el("div", { class: "ki-top" },
        chosen.length ? el("section", {}, el("h3", {}, "Valg kommunen står foran"), chosen.map(e => el("details", { id: "ke-valg-" + idOf(e) },
          el("summary", {}, el("span", {}, el("strong", {}, e.text.choice.question), " ", el("span", { class: "ki-when" }, e.text.title + ". " + (e.date ? "Dato: " + inWords(e.date) : "Ingen dato ennå") + "."))),
          el("div", { class: "ki-in" }, el("p", {}, kiTag("analyse"), " ", e.text.what), el("p", { class: "ki-refs" }, "Bygger på: ", toCard(e), " (", groundsOf(e, 1), ")"),
            el("ul", { class: "ki-options" }, e.text.choice.ways.map(w => el("li", {}, el("p", {}, kiTag("forslag"), " ", el("strong", {}, w.way)), el("p", {}, el("strong", {}, "For: "), w.for), el("p", {}, el("strong", {}, "Mot: "), w.against)))))))) : null,
        seen.length ? el("section", {}, el("h3", {}, "Se disse i sammenheng"), el("ul", { class: "ki-points" }, seen.map(p => el("li", {}, el("p", {}, kiTag("analyse"), " ", el("strong", {}, p.title + ". "), p.what),
          el("p", { class: "ki-refs" }, "Bygger på: ", p.briefs.map((b, i) => [i ? " " : "", toCard(byText.get(b), p.briefs.map(x => byText.get(x))), " (", groundsOf(byText.get(b), 1), ")"])), clarify(p))))) : null));
    return { node, chosen };
  }
  async function view(asked, focusId, focusDate) {
    const movedOn = pageWatch();
    const scope = scopeOf(asked), on = scope === "alle" ? {} : { on: scope }, list = el("div", {}), rows = [];
    let chosen = [], last, pending = null, inFlight = null;
    const cards = [], field = el("input", { type: "search", id: "ke-sok", autocomplete: "off" }), says = el("p", { class: "soft", role: "status" });
    const load = (after, button) => (inFlight = fetched(after, button).finally(() => { inFlight = null; }));
    const fetched = async (after, button) => {
      const asked = pending; pending = null;
      const body = await api("/coming-changes", { limit: scope === "alle" ? 60 : 200, after, ...on }).catch(error => { pending = asked; throw error; }), found = byWeight(body.data, scope);
      if (!rows.length) { const made = scope === "kommune" ? overview(found, body.page.patterns) : { node: null, chosen: [] }; chosen = made.chosen; load.node = made.node; }
      for (const e of found) {
        if (!last || last.date !== e.date) { last = { date: e.date, box: el("section", { class: "group" }, el("h2", { class: "small" }, e.date ? inWords(e.date) : "Vedtatt, men uten dato"),
          e.date ? null : el("p", {}, "Det er ikke bestemt når disse begynner å gjelde. Som regel er det Kongen, det vil si regjeringen, som bestemmer datoen.")) }; list.append(last.box); }
        const node = card(e, scope, chosen); last.box.append(node); cards.push({ e, node, box: last.box });
      }
      rows.push(...found);
      if (button) button.remove();
      const next = more(body, load); if (next) { list.append(next); pending = { after: body.page.next_after, button: next }; }
      if (wordsOf(field.value).length) narrow(cards, field.value);
      return body;
    };
    const body = await load(null, null);
    // A link to one change, from "Lovendringer", can lead to a row further down than the first page.
    for (let b = body; focusId && b.page.next_after && !rows.some(e => e.document_id === focusId && (e.date || "") === (focusDate || "")); ) b = await load(b.page.next_after, list.lastChild);
    if (movedOn()) return;
    const t = body.page, n = scope === "alle" ? t.changes : t["on_" + scope], dated = scope === "alle" ? t.dated : t["dated_on_" + scope];
    // The day with most changes says more than the next day, which can have one.
    const perDay = new Map(); for (const e of rows) if (e.date && e.date > today()) perDay.set(e.date, (perDay.get(e.date) || 0) + 1);
    const [busiest, onBusiest] = [...perDay].sort((x, y) => y[1] - x[1] || x[0].localeCompare(y[0]))[0] || [];
    const choice = key => { const words = SCOPES[key] + " (" + number(key === "alle" ? t.changes : t["on_" + key]) + ")"; return key === scope ? el("strong", {}, words) : link(ADDRESS + "/" + key, words); };
    // The search is on the whole list, so the pages not yet shown are fetched before the cards are narrowed.
    const find = async () => {
      const q = field.value, typed = wordsOf(q).length > 0;
      try { while (typed && (inFlight || pending)) { says.textContent = "Henter resten av listen …"; if (inFlight) await inFlight; else await load(pending.after, pending.button); } }
      catch (error) { if (!error || !error.failed) throw error; }
      if (movedOn() || q !== field.value) return;
      const shown = narrow(cards, q);
      says.textContent = !typed ? "" : "Viser " + number(shown) + " av " + number(cards.length) + (cards.length === 1 ? " endring" : " endringer") + ". Søket gjelder navnet på loven eller forskriften."
        + (pending ? " Resten av listen ble ikke hentet, så søket gjelder bare det som står på siden." : "");
    };
    field.addEventListener("input", find);
    visit("Kommende endringer");
    show(trailBar(), el("p", { class: "overline" }, link("lovendringer", "Lovendringer"), " · vedtatt, gjelder ikke ennå"),
      el("h1", { class: "small" }, scope === "alle" ? "Alt som er vedtatt og ennå ikke gjelder" : "Regelendringer " + (scope === "kommune" ? "kommunen" : "fylkeskommunen") + " bør forberede seg på"),
      scope === "alle" ? el("p", { class: "lead" }, number(t.changes) + " endringer i " + number(t.documents) + " lover og forskrifter. " + number(t.dated) + " har en dato, fordelt på " + number(t.dates) + " datoer.")
        : el("p", { class: "lead" }, number(n) + " endringer berører paragrafer som kan gi " + (scope === "kommune" ? "kommunen" : "fylkeskommunen") + " en plikt. "
          + (busiest ? number(onBusiest) + " av dem har datoen " + inWords(busiest) + ". " : "") + (n - dated ? number(n - dated) + " er vedtatt uten dato. " : ""), notReviewed()),
      load.node,
      el("p", { id: "ke-vis" }, el("strong", {}, "Vis: "), Object.keys(SCOPES).map((k, i) => [i ? " · " : "", choice(k)])),
      el("div", { class: "le-search not-in-note" }, el("label", { for: "ke-sok" }, "Søk etter en lov eller forskrift"), field, says),
      el("p", { class: "soft" }, "Én endring her er det én lov eller forskrift endrer i en annen fra én dato. Ikke med: endringer Stortinget har vedtatt, men som Lovdata ennå ikke har skrevet note om, forslag som ikke er vedtatt, lokale forskrifter og rundskriv. " + (scope === "alle" ? "" : "Under hver dato står de med flest berørte paragrafer først. "),
        link("changes", "Se det som nylig er endret"), "."),
      list, caveats(body));
    foot(body);
    if (focusId) { const e = rows.find(x => x.document_id === focusId && (x.date || "") === (focusDate || "")) || rows.find(x => x.document_id === focusId), to = e && document.getElementById(idOf(e)); if (to) setTimeout(() => { to.scrollIntoView(); to.focus({ preventScroll: true }); }, 0); }
  }
  // The list is the same for every kommune, so the short note leaves it out and keeps what is the kommune's, as it does with the hearings.
  // On a kommune leader's own page: the next dates and the laws and regulations that change then. Facts only; the texts by AI stand on the page it leads to.
  function onKommune(body) {
    const ahead = body ? byWeight(body.data, "kommune").filter(e => !e.date || e.date > today()) : [], dated = ahead.filter(e => e.date), dates = [...new Set(dated.map(e => e.date))], undated = ahead.length - dated.length;
    if (!ahead.length) return null;
    const names = date => [...new Map(dated.filter(e => e.date === date).map(e => [e.document_id, e])).values()];
    const line = e => link(ADDRESS + "/kommune/" + enc(e.document_id) + "/" + enc(e.date), nameOf(e));
    // a header with several days does not say which part each day is for, so the name alone would say too much
    const unsaid = e => e.parts.every(p => p.change === "starts_in_part") ? " (Lovdata sier ikke hvilke deler det gjelder)" : "";
    return el("section", { class: "group", id: "k-kommende", tabindex: "-1", "data-in-full": "" }, el("h2", { class: "small" }, "Regelendringer på vei"),
      el("p", {}, number(ahead.length) + " vedtatte endringer berører paragrafer som kan gi kommunen en plikt. De er like for alle kommuner. ", notReviewed()),
      el("ul", { class: "list" }, dates.slice(0, 2).map(date => { const at = names(date), shown = at.slice(0, 6), times = e => dated.filter(x => x.date === date && x.document_id === e.document_id).length, rest = dated.filter(x => x.date === date).length - shown.reduce((n, e) => n + times(e), 0);
        // Two acts can change one law on one day: it is named once with how many, and what is left is counted in changes, so that the lines add up to the total (issue #1030)
        return el("li", {}, el("strong", {}, inWords(date) + ": "), shown.map((e, i) => [i ? ", " : "", line(e), times(e) > 1 ? " (" + number(times(e)) + " endringer)" : "", unsaid(e)]), rest ? " og " + number(rest) + " til." : "."); }),
        dates.length > 2 ? el("li", {}, number(dated.filter(e => !dates.slice(0, 2).includes(e.date)).length) + " endringer på " + number(dates.length - 2) + " senere " + (dates.length === 3 ? "dato" : "datoer") + ".") : null,
        undated ? el("li", {}, number(undated) + " er vedtatt uten dato.") : null),
      el("p", {}, link(ADDRESS, "Se hva som endres, og hva kommunen bør avklare")));
  }
  // ---- above the text of a section or a law: that it changes on a known day, or that the day is not known (issue #999) ----
  // Only a note under the section itself counts for a section; a note on a chapter or the whole document says nothing of which words change.
  // The day is the one Lovdata's note gives, never a guess: without one, the line says that the day is not decided or not given.
  const OWN = ["change", "add", "repeal", "heading"];
  const ofSection = (entries, sectionId) => (entries || []).flatMap(e => e.parts.filter(p => p.section_id === sectionId && OWN.includes(p.change)).map(p => ({ e, p })));
  const addressOf = e => ADDRESS + "/alle/" + enc(e.document_id) + "/" + enc(e.date || "");
  const whenWords = (e, p) => !e.date ? (p.timing === "not_decided" ? ", men datoen er ikke bestemt" : ", men Lovdata oppgir ikke når")
    : (p.timing === "effect" ? " med virkning fra " : p.change === "add" ? ", gjelder fra " : " fra ") + day(e.date) + (e.date <= today() ? " (datoen er passert)" : "");
  const verbOf = p => p.change === "add" ? "Ny paragraf" : p.change === "repeal" ? "Oppheves" : p.change === "heading" ? "Får ny overskrift" : "Endres";
  const byAct = e => e.act_id && e.act_id !== e.document_id ? [" ved ", act(e)] : "";
  // Lovdata writes the future ("Endres ved") while the text shown is the old one, and the past ("Endret ved") when it already has the new words.
  // Both are read case-blind and in nynorsk too («Vert endra ved», and «oppheves» after another act in the same note); a verb that is neither says nothing.
  const ahead = p => /^(endres|tilføyes|oppheves|vert)\b/i.test(p.note || ""), done = p => /^(endret|endra|tilføyd|tilføydd|opphevet|oppheva)\b/i.test(p.note || "");
  function sectionNotice(entries, s) {
    const found = ofSection(entries, s.id);
    if (!found.length) return null;
    const added = found.some(x => x.p.change === "add"), shown = Boolean((s.text || "").trim()), old = shown && found.some(x => x.p.change !== "add" && ahead(x.p)), told = shown && found.some(x => x.p.change !== "add" && done(x.p));
    return el("div", { class: "note coming-notice", role: "note" },
      found.map(({ e, p }) => el("p", {}, el("strong", {}, verbOf(p) + (e.date ? whenWords(e, p) : "")), byAct(e), e.date ? "" : whenWords(e, p), ". ", link(addressOf(e), "Se hva som endres"), ".")),
      added && !(s.text || "").trim() ? el("p", { class: "soft" }, "Paragrafen gjelder ikke ennå, og vi har ikke teksten i dataene. De nye ordene står i endringen.") : null,
      old ? el("p", { class: "soft" }, "Teksten under er slik den er før endringen.") : null,
      told ? el("p", { class: "soft" }, "Lovdatas note sier at teksten under allerede har de nye ordene.") : null);
  }
  // On the page of a law or regulation: one line for each act and day, with the sections it changes. The document's own start and end stand in its header line.
  function documentNotice(entries) {
    const rows = (entries || []).map(e => ({ e, parts: e.parts.filter(p => p.stands_under !== "header" && p.change !== "amending_act") })).filter(x => x.parts.length);
    if (!rows.length) return null;
    const named = parts => { const all = [...new Set(parts.map(p => titled(p)))], shown = all.slice(0, 5); const words = all.length > shown.length ? [...shown, number(all.length - shown.length) + " til"] : shown; return words.length > 1 ? words.slice(0, -1).join(", ") + " og " + words[words.length - 1] : words[0]; };
    return el("div", { class: "note coming-notice", role: "note" }, el("p", {}, el("strong", {}, "Vedtatte endringer som ikke gjelder ennå")),
      el("ul", {}, rows.map(({ e, parts }) => el("li", {}, el("strong", {}, e.date ? "Fra " + day(e.date) + (e.date <= today() ? " (datoen er passert)" : "") : "Dato ikke bestemt"),
        ": " + named(parts), byAct(e), ". ", link(addressOf(e), "Se hva som endres"), "."))),
      el("p", { class: "soft" }, "Teksten på siden er slik den var da dataene ble hentet."));
  }
  // For the jurist's workbench: one fact for each act and day that changes sections on the list, with a sentence for "Når" (`days`) and one for
  // each section (`of`), in the shape of dutyList.changesOf; `rows` is empty, since the card's link to an announcement is for a change made. `label` is the workbench's mark for a fact, and `refs` its sources.
  const SAYS = { change: "endres", add: "er ny", repeal: "oppheves", heading: "får ny overskrift" };
  function facts(entries, rows, refs, label) {
    const listed = new Map(rows.map(r => [r.id, r])), and = list => list.length > 1 ? list.slice(0, -1).join(", ") + " og " + list[list.length - 1] : list[0];
    return (entries || []).map(e => {
      const hit = e.parts.filter(p => listed.has(p.section_id) && OWN.includes(p.change));
      if (!hit.length) return null;
      const said = OWN.filter(c => hit.some(p => p.change === c)).map(c => and([...new Set(hit.filter(p => p.change === c).map(p => listed.get(p.section_id).number))]) + " " + SAYS[c]);
      const when = e.date ? (hit.every(p => p.timing === "effect") ? "med virkning fra " : "fra ") + day(e.date) : hit.some(p => p.timing === "not_decided") ? "datoen er ikke bestemt" : "Lovdata oppgir ikke når";
      const by = e.act_id && e.act_id !== e.document_id ? " ved " + actWords(hrefOf(e.act_id)) : "";
      const text = e.date ? "Vedtatt endring " + when + ": " + and(said) + by + "." : "Vedtatt endring: " + and(said) + by + ", men " + when + ".";
      const list = { publisher: "Forvaltningstvilling Norge", title: "Kommende endringer i " + nameOf(e), url: String(location.href || "").split("#")[0] + "#" + addressOf(e), date: "Lest fra Lovdatas note" };
      return { label, text, refs: [...refs, list], days: [text], rows: new Map(), address: addressOf(e), of: new Map(hit.map(p => [p.section_id, text])) };
    }).filter(Boolean);
  }
  return { view, card, overview, wordsOf, named, narrow, onKommune, sectionNotice, documentNotice, facts, forKommune: () => api("/coming-changes", { on: "kommune", limit: 200 }) };
})();
