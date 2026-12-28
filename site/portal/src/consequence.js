// ---- if this provision is changed: which kommuner, how many people, what it costs, which services (the owner, 26 Dec 2026) ----
// One answer to the four questions, for one section, for several or for a whole law, so that every page that shows a provision says the
// same. What rests on it comes from /v1/consequences, and each kommune's spending from /v1/kommune-spending. The page never says what a
// change will do: it says what rests on the provision today, and lets the reader put in an assumption of their own about the cost.
//   consequence.block(target)       the whole answer; target is { sections: [ids] } or { document: id }, with `name`, the words for it
//                                  With `calculator: false` the reader's own percent is left to the page around it; the node's said() is the answers as lines of text
//   consequence.fold(target)        the same behind one line, fetched when the reader opens it, for a list
//   consequence.facts(target)       what the answer is made of, and consequence.statements(facts): the four answers as plain data with their
//                                   sources ({ id, question, answer, text, refs, by }), for a text the reader copies into another system
const consequence = (() => {
  const QUESTIONS = { kommuner: "Hvilke kommuner kan bli påvirket?", people: "Hvor mange innbyggere kan bli berørt?", cost: "Hva koster det?", services: "Hvilke tjenester må oppdateres?" };
  const SHOWN = 6, table = (n, title, year) => ({ publisher: "SSB", title: "Tabell " + n + ": " + title, url: "https://www.ssb.no/statbank/table/" + n, date: "Tall for " + year });
  const once = (rows, key) => [...new Map(rows.map(r => [key(r), r])).values()], count = (n, one, many) => number(n) + " " + (n === 1 ? one : many);
  const listed = words => words.length < 2 ? words.join("") : words.slice(0, -1).join(", ") + " og " + words[words.length - 1];
  const few = (words, most = 4) => words.length <= most ? listed(words) : words.slice(0, most).join(", ") + " og " + number(words.length - most) + " til";
  const quotes = s => "«" + s + "»", paramsOf = t => t.document ? { document: t.document } : { sections: t.sections.join(",") };
  const makersOf = rows => [...new Set(rows.map(r => r.generated_by.model + " " + r.generated_by.version + ", " + day(r.written_on)))].join("; ");
  const readings = f => f.services.flatMap(s => s.sections), whole = t => Boolean(t.document) || (t.sections || []).length > 1;

  async function facts(target) {
    const body = await api("/consequences", paramsOf(target));
    return { target, ...body.data, body };
  }
  // What SSB has on the KOSTRA functions of some services. A function that several of them share is counted once.
  function spendingOf(services) {
    const spending = once(services.flatMap(s => s.spending), r => r.level + r.code);
    return { own: spending.filter(r => r.level === "kommune"), county: spending.filter(r => r.level === "fylkeskommune") };
  }
  // The figures of the services the reader has chosen.
  async function figuresOf(services) {
    const { own, county } = spendingOf(services);
    const body = own.length ? await api("/kommune-spending", { functions: own.map(r => r.code).join(",") }).catch(notThere) : null;
    return { own, county, kommuner: body ? body.data : null, year: body ? body.page.year : null, residentsYear: body ? body.page.residents_year : null, body,
      people: once([...services.flatMap(s => (s.counts || []).map(c => ({ id: c.id, n: c.count, words: c.words, year: c.year, table: c.ssb_table, label: c.contents_label, by: { generated_by: c.generated_by, written_on: c.drafted } }))),
        ...services.flatMap(s => s.users.map(u => ({ id: u.id, n: u.users, words: "brukere (" + lowerFirst(u.users_label) + ")", year: u.users_year, table: u.users_table ? u.users_table.replace(/^ssb:table:/, "") : null, label: u.users_label })))], r => r.id) };
  }
  const net = rows => rows.reduce((n, r) => n + r.net, 0), levelsOf = services => new Set(services.flatMap(s => s.level.split(" og ").map(l => ["fylkeskommune", "stat"].includes(l) ? l : "kommune")));

  // The four answers in words, with what each rests on. The page draws these, and a workbench can put them in its text.
  function statements(f, g, services = f.services) {
    const t = f.target, it = t.name, names = few(services.map(s => quotes(s.label))), levels = levelsOf(services), out = [], ties = services === f.services ? readings(f) : services.flatMap(s => s.sections || [s]);
    const add = (id, answer, text, refs = [], by = []) => out.push({ id, question: QUESTIONS[id], answer, text, refs, by });
    const accounts = g && g.own.length ? [table("12367", "KOSTRA-regnskapet", g.own[0].year)] : [], county = g && g.county.length ? [table("12368", "KOSTRA-regnskapet for fylkeskommunene", g.county[0].year)] : [];
    const stateOnly = services.length > 0 && [...levels].every(l => l === "stat");
    const notRead = " Vi har ikke undersøkt om " + it + " bare gjelder noen kommuner.";
    if (g && g.kommuner) {
      const with_ = g.kommuner.filter(k => k.net), all = with_.length === g.kommuner.length;
      add("kommuner", all ? "Alle de " + number(g.kommuner.length) + " kommunene" : number(with_.length) + " av " + number(g.kommuner.length) + " kommuner",
        "Så mange hadde utgifter eller inntekter på dette i regnskapet for " + g.year + ", regnet etter " + (g.own.length === 1 ? "KOSTRA-funksjonen " : "KOSTRA-funksjonene ") + few(g.own.map(r => quotes(r.label))) + "." + (all ? "" : " En kommune uten utgift kan likevel være berørt, for eksempel når en annen kommune gjør oppgaven for den.") + (g.county.length ? " Fylkeskommunene har også slike tjenester." : "") + notRead, accounts, ties);
    } else if (services.length && stateOnly && !f.duties.kommune && !f.duties.fylkeskommune) add("kommuner", "Vi har ikke funnet noen", "Tjenestene vi har koblet til " + it + ", ytes av staten. Det betyr ikke at ingen kommuner påvirkes.", [], ties);
    else if (services.length && !stateOnly) add("kommuner", levels.has("kommune") ? (levels.has("fylkeskommune") ? "Kommunene og fylkeskommunene" : "Kommunene") : "Fylkeskommunene", "De yter tjenesten. Vi har ikke tall for hver av dem." + notRead, county, ties);
    else if (f.duties.kommune || f.duties.fylkeskommune) add("kommuner", f.duties.kommune ? "Kan gjelde kommunene" : "Kan gjelde fylkeskommunene", (whole(t) ? count(Math.max(f.duties.kommune, f.duties.fylkeskommune), "paragraf har", "paragrafer har") : "Paragrafen har") + " ord som kan legge en plikt på dem. Ingen har validert det." + notRead);
    else add("kommuner", "Det kan vi ikke svare på", "Vi har ikke funnet ord som legger en plikt på kommunen, og ikke koblet " + it + " til en tjeneste. Det betyr ikke at ingen kommuner påvirkes.");

    const recipients = once(services.filter(s => s.recipients), s => s.recipients).map(s => s.recipients);
    if (g && g.people.length) add("people", g.people.length === 1 ? number(g.people[0].n) + " " + g.people[0].words : count(g.people.length, "tall", "tall") + " for hvem tjenestene når", (g.people.length === 1 ? "Tallet er for hele landet i " + g.people[0].year + " og gjelder hele tjenesten, ikke " + it + "."
      : g.people.slice(0, SHOWN).map(p => number(p.n) + " " + p.words + ", " + p.year).join("; ") + ". Tallene er for hele landet og hele tjenester, ikke for " + it + ". De kan ikke legges sammen, for samme person kan ha flere tjenester."),
      once(g.people.filter(p => p.table), p => p.table).map(p => table(p.table, p.label, p.year)), g.people.filter(p => p.by).map(p => p.by));
    else add("people", services.length ? "Vi har ikke tallet" : "Det kan vi ikke svare på", recipients.length ? "Tjenesten er for: " + recipients.slice(0, 3).join("; ") + "." + (recipients.length > 3 ? " Og flere." : "") + " Vi har ikke funnet et tall fra SSB for hvor mange det er." : "Vi trenger en tjeneste å telle brukere av, og den koblingen mangler.", [], recipients.length ? ties : []);

    if (g && (g.own.length || g.county.length)) {
      const parts = [g.own.length ? "kommunene brukte " + kroner(net(g.own)) : null, g.county.length ? "fylkeskommunene brukte " + kroner(net(g.county)) : null].filter(Boolean), year = (g.own[0] || g.county[0]).year;
      add("cost", kroner(g.own.length ? net(g.own) : net(g.county)) + " i året i dag", "Det er netto driftsutgifter i " + year + ": " + listed(parts) + ". Beløpet gjelder hele KOSTRA-funksjoner (" + few([...g.own, ...g.county].sort((a, b) => b.net - a.net).map((r, i, all) => quotes(r.label) + (all.length > 1 ? " " + kroner(r.net) : ""))) + "), ikke " + it + " alene. Hva en endring vil koste, finnes det ikke tall for.", [...accounts, ...county], ties);
    } else add("cost", services.length ? "Vi har ikke tallet" : "Det kan vi ikke svare på", services.length ? "SSB har ikke et regnskapstall for " + names + " som egen tjeneste." : "Vi trenger en tjeneste med regnskapstall, og den koblingen mangler.", [], services.length ? ties : []);

    const further = f.further.length ? " " + count(f.further.length, "annen tjeneste", "andre tjenester") + " henger sammen med " + it + " gjennom en annen bestemmelse." : "";
    const rest = [f.regulations.length ? count(f.regulations.length, "forskrift", "forskrifter") + " gitt med hjemmel her" : null, f.forms.length ? count(f.forms.length, "skjema", "skjemaer") + " med hjemmel her" : null, f.places ? count(f.places, "sted", "steder") + " i regelverket som viser hit" : null].filter(Boolean);
    // Those that name the whole law are not counted with a section's own, but are said beside them: a change to the section can matter to them too (issue #1016).
    const named = f.naming_the_whole || { documents: [], regulations: [], forms: [] }, kinds = new Set(named.documents.map(kindOfId)), act = kinds.size > 1 ? "loven eller forskriften" : kinds.has("law") ? "loven" : "forskriften", more = [named.regulations.length ? count(named.regulations.length, "forskrift", "forskrifter") : null, named.forms.length ? count(named.forms.length, "skjema", "skjemaer") : null].filter(Boolean);
    const check = (rest.length ? " Sjekk også " + listed(rest) + "." : "") + (more.length ? " I tillegg oppgir " + listed(more) + " hele " + act + " som hjemmel, uten å nevne " + it + "." : "");
    if (f.services.length) add("services", count(f.services.length, "tjeneste", "tjenester") + " må sjekkes", few(f.services.map(s => quotes(s.label)), SHOWN) + ". Om " + (f.services.length === 1 ? "den" : "de") + " må oppdateres, avhenger av hva endringen går ut på." + further + check, [], readings(f));
    else add("services", f.further.length ? "Ingen direkte, men " + count(f.further.length, "tjeneste", "tjenester") + " kan være berørt" : "Vi har ikke koblet noen tjeneste hit", f.further.length ? "De henger sammen med " + it + " gjennom en annen bestemmelse: " + few(f.further.map(s => quotes(s.label)), SHOWN) + "." + check : "Listen over tjenester er ikke fullstendig, så det kan likevel finnes tjenester som må oppdateres." + check, [], f.further);
    return out;
  }

  // The answer on cost alone, as the four have it, for a page that shows it without the rest. Null where no service has a figure.
  function costOf(f) {
    const g = { ...spendingOf(f.services), kommuner: null, people: [] };
    return g.own.length || g.county.length ? { ...statements(f, g).find(s => s.id === "cost"), functions: g.own.length + g.county.length, own: g.own.length > 0, amount: kroner(net(g.own.length ? g.own : g.county)) } : null;
  }

  // One answer as a line of plain text, with its sources, for a text the reader copies. A figure of SSB's is tied to the provision by AI
  // too, so a line with a figure says so when any of the answers does.
  const asLine = (s, all) => s.question + " " + s.answer + ". " + s.text + (s.refs.length ? " Kilde: " + s.refs.map(r => r.publisher + ", " + r.title + ", " + r.url).join("; ") + "." : "") + (s.by.length ? " [Koblet av KI (" + makersOf(s.by) + "), ikke validert]" : s.refs.length && all.some(x => x.by.length) ? " [Tallet er kildens. Koblingen til bestemmelsen er laget av KI (" + makersOf([...new Set(all.flatMap(x => x.by))]) + "), ikke validert]" : "");

  // ---- on the page ------------------------------------------------------------------------------------------------------------------
  let made = 0;
  const HOW = { section: "KI leste tjenesten ut av teksten i paragrafen", duty: "KI leste tjenesten ut av plikten i paragrafen", place: "KI koblet tjenesten til kapitlet eller dokumentet paragrafen står i, ut fra overskriften" };
  const THROUGH = { under: ["En forskrift gitt med hjemmel her gjelder tjenesten", "Forskriften"], basis: ["Paragrafen forskriften er gitt med hjemmel i, gjelder tjenesten", "Paragrafen"], refers: ["En paragraf som gjelder tjenesten, viser hit", "Paragrafen"] };
  const folding = (items, words) => items.length <= SHOWN + 1 ? el("ul", { class: "list" }, items) : [el("ul", { class: "list" }, items.slice(0, SHOWN)), el("details", { class: "more" }, el("summary", {}, words(items.length - SHOWN)), el("ul", { class: "list" }, items.slice(SHOWN)))];
  const serviceItem = (f, s) => el("li", {}, link("service-type/" + enc(s.id), s.label), s.registered_services.length ? el("span", { class: "soft" }, " · " + count(s.registered_services.length, "digital tjeneste", "digitale tjenester") + " registrert av kommuner") : null,
    el("div", { class: "soft" }, whole(f.target) && s.sections.length > 1 ? "Koblet til " + number(s.sections.length) + " paragrafer." : [HOW[s.sections[0].by] + ".", whole(f.target) ? [" ", link("section/" + enc(s.sections[0].section_id), "Se paragrafen")] : null]));
  const furtherItem = s => el("li", {}, link("service-type/" + enc(s.id), s.label), el("div", { class: "soft" }, THROUGH[s.how][0] + ". ", link(s.through_section_id ? "section/" + enc(s.through_section_id) : "document/" + enc(s.through_document_id), "Se " + THROUGH[s.how][1].toLowerCase()), s.links > 1 ? " (" + number(s.links) + " slike lenker)" : "", "."));
  const small = thousands => Math.abs(thousands) < 1000 ? number(Math.round(thousands * 1000)) + " kr" : kroner(thousands);   // under a million, kroner in full

  // While an answer is on its way the box says what a copy made now is to say in its place (issue #921): share.js and note.js read it.
  const waits = (box, name, on) => on ? box.setAttribute("data-waiting", "Svaret på hvem og hva som bygger på " + name + ", var ikke hentet da teksten ble kopiert.") : box.removeAttribute("data-waiting");

  // The answer stands on many pages, under headings of different levels, so its own follow the one above it and skip none (issue #1046).
  function levels(box, o) {
    const above = [...document.querySelectorAll("h1, h2, h3, h4, h5")].filter(h => !box.contains(h) && box.compareDocumentPosition(h) & Node.DOCUMENT_POSITION_PRECEDING).pop();
    const wanted = Number((o.level || "h3")[1]), next = above ? Number(above.tagName[1]) + 1 : wanted, head = Math.min(wanted, next);
    return ["h" + head, "h" + (o.bare ? Math.min(wanted + 1, next) : head + 1)];
  }
  function draw(box, f, options) {
    const id = "konsekvens-" + ++made, o = options || {}, [head, below] = levels(box, o), direct = f.services, answers = el("div", { class: "four" }), wide = el("div", {}), body = el("div", {});
    const pick = el("select", { id: id + "-tjeneste" }, direct.length > 1 ? el("option", { value: "" }, "Alle " + number(direct.length) + " tjenestene samlet") : null, direct.length ? null : el("option", { value: "" }, "Velg en tjeneste"),
      direct.map(s => el("option", { value: s.id }, s.label)), f.further.length ? el("optgroup", { label: "Henger sammen gjennom en annen bestemmelse" }, f.further.map(s => el("option", { value: s.id }, s.label))) : null);
    const percent = el("input", { type: "number", id: id + "-prosent", min: "-100", max: "100", step: "any", inputmode: "decimal" }), kommune = el("select", { id: id + "-kommune" }), sum = el("div", { role: "status", "aria-live": "polite" });
    let g = null, run = 0;
    const chosen = () => pick.value ? [...direct, ...f.further].filter(s => s.id === pick.value) : direct, share = () => { const p = Number(percent.value); return percent.value !== "" && Number.isFinite(p) && Math.abs(p) <= 100 ? p : null; };
    let kommuneTable = null;
    const reckon = () => {
      const p = share(), k = g && g.kommuner ? g.kommuner.find(r => r.region_code === kommune.value) : null, line = (name, thousands, residents) => thousands > 0 ? el("p", {}, el("strong", {}, name + ": " + signed(thousands * p / 100, small) + " i året"), ", fra " + small(thousands) + " til " + small(thousands * (1 + p / 100)) + "." + (residents ? " Det er " + signed(Math.round(thousands * 10 * p / residents), n => number(n) + " kr") + " per innbygger." : ""))
        : el("p", {}, el("strong", {}, name + ": "), "nettoutgiften er null eller mindre i regnskapet, så en prosent av den sier lite.");
      if (kommuneTable) kommuneTable.redraw();
      sum.replaceChildren(...(percent.validity.badInput || (percent.value !== "" && p === null) ? [el("p", { class: "error" }, "Skriv et tall mellom −100 og 100.")]
        : p === null ? [k ? el("p", {}, el("strong", {}, k.region_name + ": " + (k.net === null ? "SSB har ikke tall" : small(k.net) + " i " + g.year)), k.net !== null && k.residents ? ", " + number(Math.round(k.net * 1000 / k.residents)) + " kr per innbygger." : ".") : el("p", { class: "soft" }, "Skriv en prosent, så regner vi ut beløpet. Vi foreslår ingen.")]
        : [line(g.own.length ? "Kommunene samlet" : "Fylkeskommunene samlet", net(g.own.length ? g.own : g.county), null), k && k.net !== null ? line(k.region_name, k.net, k.residents) : ""]));
    };
    percent.addEventListener("input", reckon); kommune.addEventListener("change", reckon);
    const card = (s, ...more) => el("section", { class: "answer", "data-question": s.id }, el(below, {}, s.question), el("p", { class: "figure" }, s.answer), el("p", {}, s.text),
      s.refs.length ? el("p", { class: "soft source" }, "Kilde: ", s.refs.map((r, i) => [i ? ", " : "", outside(r.url, r.publisher + ", " + r.title.replace(/^Tabell/, "tabell"))]), ".") : null, more);
    const allKommuner = () => { const inside = el("div", {}), fold = el("details", { class: "more" }, el("summary", {}, "Se utgift og innbyggere i hver kommune"), inside);
      fold.addEventListener("toggle", () => { if (!fold.open || inside.childNodes.length) return;
        kommuneTable = dataTable("Netto driftsutgifter i " + g.year + " for hele KOSTRA-funksjonene, og innbyggere i " + g.residentsYear + ". Et høyt eller lavt tall er ingen dom over kommunen.", [{ head: "Kommune", value: r => r.region_name, cell: r => link("kommune/" + enc(r.region_code), r.region_name) }, { head: "Innbyggere", number: true, value: r => r.residents },
          { head: "Utgift", number: true, value: r => r.net, cell: r => r.net === null ? "–" : small(r.net) }, { head: "Kroner per innbygger", number: true, value: r => r.net === null || !r.residents ? null : Math.round(r.net * 1000 / r.residents) },
          { head: "Endring i året med prosenten din", number: true, value: r => share() === null || r.net === null || r.net <= 0 ? null : r.net * share() / 100, cell: r => share() === null || r.net === null || r.net <= 0 ? "–" : signed(r.net * share() / 100, small) }], g.kommuner, { id: id + "-tabell", label: "Finn kommune", sort: 0 });
        inside.append(kommuneTable); });
      return fold; };
    async function fill() {
      const mine = ++run, services = chosen();
      answers.setAttribute("aria-busy", "true"); waits(box, f.target.name, true);
      let next; try { next = services.length ? await figuresOf(services) : null; } catch (error) { if (!error || !error.failed) throw error; if (mine === run) { waits(box, f.target.name, false); answers.removeAttribute("aria-busy"); answers.replaceChildren(notFetched("tallene", fill)); wide.replaceChildren(); } return; }
      if (mine !== run) return;
      g = next; kommuneTable = null;
      const four = statements(f, g, services), [who, people, cost, which] = four, mine_ = keep.get("kommune");
      if (g && g.kommuner) kommune.replaceChildren(el("option", { value: "" }, "Ingen valgt"), ...[...g.kommuner].sort((a, b) => a.region_name.localeCompare(b.region_name, "nb")).map(k => el("option", { value: k.region_code, selected: k.region_code === (kommune.value || o.kommune || mine_) ? "" : null }, k.region_name)));
      answers.replaceChildren(card(who), card(people),
        card(cost, g && (g.own.length || g.county.length) && o.calculator !== false ? el("div", { class: "assume not-in-note" }, el("p", {}, el("strong", {}, "Prøv din egen forutsetning")), el("p", {}, el("label", { for: percent.id }, "Endringen gjør at utgiften endrer seg med"), " ", percent, " prosent"), g.kommuner ? el("p", {}, el("label", { for: kommune.id }, "Se også én kommune"), " ", kommune) : null, sum) : null),
        card(which, direct.length ? folding(direct.map(s => serviceItem(f, s)), n => "Vis de " + number(n) + " andre") : null,
          f.further.length ? el("details", { class: "more" }, el("summary", {}, "Se tjenester som henger sammen gjennom en annen bestemmelse (" + number(f.further.length) + ")"), el("p", { class: "soft" }, "En slik lenke sier at to bestemmelser henger sammen. Den sier ikke at tjenesten blir berørt."), el("ul", { class: "list" }, f.further.map(furtherItem))) : null));
      wide.replaceChildren(...(g && g.kommuner ? [allKommuner()] : []));   // the table needs the width of the page, so it stands under the four answers
      answers.removeAttribute("aria-busy"); waits(box, f.target.name, false);
      box.said = () => four.map(s => asLine(s, four));
      reckon();
    }
    pick.addEventListener("change", fill);
    const made_ = makersOf([...readings(f), ...f.further]);
    body.append(...[made_ ? el("p", {}, notReviewed(), " KI har koblet tjenestene til " + f.target.name + " (" + made_ + "). Tallene er SSBs.") : null,
      direct.length + f.further.length > (direct.length ? 1 : 0) ? el("p", { class: "pick not-in-note" }, el("label", { for: pick.id }, "Vis tall for"), " ", pick) : null, answers, wide, caveats(f.body)].filter(Boolean));
    box.replaceChildren(...[o.bare ? null : el(head, { id: id }, "Hvis " + f.target.name + " endres"), el("p", { class: "soft" }, "Svaret viser hva som bygger på " + f.target.name + " i dag. Det sier ikke hva en endring vil føre til."), body].filter(Boolean));
    return fill();
  }
  // The place is on the page at once, so that nothing waits for it and nothing falls with it.
  function block(target, options) {
    const o = options || {}, box = el("section", { class: "consequence", id: o.id || null, tabindex: o.id ? "-1" : null, "aria-label": "Hvis " + target.name + " endres" }, el("p", { class: "soft", role: "status" }, "Henter hvem og hva som bygger på " + target.name + " …"));
    const start = async () => {
      waits(box, target.name, true);
      try { const f = await facts(target); await draw(box, f, o); if (o.then) o.then(f); }
      catch (error) { waits(box, target.name, false); if (error && error.failed) box.replaceChildren(notFetched("svaret", start)); else box.replaceChildren(el("p", {}, "Vi har ikke dataene som trengs for å svare på dette nå.")); }
    };
    box.said = () => [];   // the answers as plain text, once they have come
    box.ready = start();
    return box;
  }
  function fold(target, options) {
    const inside = el("div", {}), node = el("details", { class: "more consequence-fold not-in-note" }, el("summary", {}, (options || {}).words || "Hvem påvirkes, og hva koster det?"), inside);
    node.addEventListener("toggle", () => { if (node.open && !inside.childNodes.length) inside.append(block(target, { level: "h4", ...options })); });
    return node;
  }

  // One line in a list: the way to the page that answers for the section. For several that change together: the answer for all of them at once.
  const way = id => id ? el("div", { class: "not-in-note" }, link("konsekvens/" + enc(id), "Hvem påvirkes hvis paragrafen endres?")) : null;
  const MOST = 500;   // sections in one request, as the route has it
  const ofChange = ids => { const sections = [...new Set(ids)]; return sections.length && sections.length <= MOST ? fold({ sections, name: sections.length === 1 ? "paragrafen" : "disse paragrafene" }, { bare: true, words: "Hvem påvirkes av at " + (sections.length === 1 ? "paragrafen" : "paragrafene") + " endres, og hva koster tjenestene?" }) : null; };

  // ---- the page of its own: #konsekvens finds the provision, #konsekvens/<section or document> answers ------------------------------
  const EXAMPLES = [["section:2011-06-24-30:kapittel-3-paragraf-2", "Helse- og omsorgstjenesteloven § 3-2"], ["section:2005-06-17-64:kapittel-4-paragraf-6", "Barnehageloven § 16"], ["section:2009-12-18-131:kapittel-4-paragraf-2", "Sosialtjenesteloven § 18"]];
  async function view(asked) {
    const movedOn = pageWatch();
    const find = () => [el("section", { class: "group" }, el("h2", { class: "small" }, "Velg en bestemmelse"), sectionFinder("Hvilken paragraf vil dere endre?", "konsekvens/"),
      el("p", { class: "soft" }, "Gjelder det en hel lov eller forskrift? ", link("lover", "Finn den i listen"), ", og velg «Hvis loven endres» på siden dens."))];
    const top = lead => [trailBar(), el("p", { class: "overline" }, "Konsekvenser"), el("h1", { class: "small" }, "Hvis vi endrer denne bestemmelsen, hvem påvirkes, og hva koster det?"), el("p", { class: "lead" }, lead)];
    if (!asked) {
      const examples = (await Promise.all(EXAMPLES.map(([id, words]) => api("/sections/" + enc(id)).then(b => ({ id, words, title: sectionOwnTitle(b.data.number, b.data.title), body: b }), notThere)))).filter(Boolean);
      if (movedOn()) return;
      visit("Konsekvenser");
      show(...top("Velg en paragraf. Du får vite hvilke kommuner som kan bli påvirket, hvor mange innbyggere det gjelder, hva tjenestene koster i dag, og hvilke tjenester som må sjekkes. Det vi ikke vet, sier vi."), find(),
        examples.length ? el("section", { class: "group" }, el("h2", { class: "small" }, "Eller prøv en av disse"), el("ul", { class: "list" }, examples.map(e => el("li", {}, link("konsekvens/" + enc(e.id), e.words), e.title ? el("div", { class: "soft" }, e.title) : null)))) : null);
      const from = examples.length ? examples[0].body : await api("/build");
      if (movedOn()) return;
      foot(from);
      return;
    }
    let held = null;
    const isSection = asked.startsWith("section:"), body = await api((isSection ? "/sections/" : "/documents/") + enc(asked)), d = isSection ? body.data.document : body.data, law = docName(d.title, d.short_title), full = isSection ? law + " " + sectionHeadWithTitle(body.data.number, body.data.title) : law;
    if (movedOn()) return;
    const name = isSection ? sectionHeadWithTitle(body.data.number, body.data.title) : itOf(d)[0], answer = block(isSection ? { sections: [asked], name } : { document: asked, name }, { level: "h2", bare: true, then: f => { held = f; } });
    visit("Konsekvens: " + short(full, 26));
    show(trailBar(), el("p", { class: "overline" }, "Konsekvenser"), el("h1", { class: "small" }, "Hvis " + lowerFirst(full) + " endres"), isSection && sectionOwnTitle(body.data.number, body.data.title) ? el("p", { class: "lead" }, sectionOwnTitle(body.data.number, body.data.title)) : null, atLovdata(d, isSection ? body.data : undefined), answer,
      isSection && body.data.text ? el("details", {}, el("summary", {}, "Les paragrafen"), el("p", { style: "white-space:pre-line" }, body.data.text)) : null,
      el("section", { class: "group not-in-note" }, el("h2", { class: "small" }, "Gå videre"), el("ul", { class: "list" }, [isSection ? ["lab/", "Prøv en ny ordlyd i Lovlab"] : null, isSection ? ["arbeidsbenk/paragraf/", "Lag et utkast til konsekvenskapittel, med alternativer"] : null, [isSection ? "section/" : "document/", "Se alt som er knyttet til " + (isSection ? "paragrafen" : name)]].filter(Boolean).map(([at, words]) => el("li", {}, link(at + enc(asked), words))), isSection ? el("li", {}, link("konsekvens/" + enc(d.id), "Se hva som gjelder hvis hele " + itOf(d)[0] + " endres"), " · ", link("document/" + enc(d.id), "Åpne " + itOf(d)[0])) : null, el("li", {}, link("konsekvens", "Velg en annen bestemmelse")))));
    await answer.ready;
    if (movedOn()) return;
    foot(body, ...(held ? [held.body] : []));
  }
  return { QUESTIONS, facts, figuresOf, statements, costOf, block, fold, way, ofChange, view };
})();
