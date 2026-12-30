// ---- the status of one kommune for a member of its kommunestyre (issue #753): #folkevalgt/<kommune's number> opens with this ----
// Three things, in this order: where the kommune stands now, what the reader should look into, and what the kommune can do. The first two are facts and are
// picked by a rule that stands on the page. The questions and the ways to go are a language model's, in the KI block. Nothing is weighed or added up to a mark.
const kommuneStatus = (() => {
  const { say, plain, lower, listed, several, cell, groupOf, standing, lawRefs, claimList, questions, ideasOf, PLACE, WAY, OUT, at, thenNumber } = topicPages.parts;
  const MOST = 5, TOPICS_SHOWN = 3, READY_TOPIC = "brann-og-beredskap", CHANCES_ELSE = ["naering", "okonomi", "arbeidsgiver"];
  const percent = (now, then) => Math.round((then / now - 1) * 100);
  const figureOf = (whole, id) => { for (const t of whole.topics) { const f = t.figures.find(x => x.id === id); if (f) return f; } return null; };
  const peopleOf = (page, group, series, year) => { const own = (page ? page.population || [] : []).filter(r => r.group_id === "group:age:" + group && r.series === series && (!year || r.year === year)); return own.length ? own.reduce((a, b) => a.year > b.year ? a : b) : null; };
  const has = (f, mine) => f && mine[f.id] && mine[f.id].value !== null && !mine[f.id].doubtful;

  // Where the kommune stands: one row for each part, with what has changed and the source.
  function rowsOf(whole, k, page, code) {
    const mine = k.figures, given = id => { const f = figureOf(whole, id); return has(f, mine) ? f : null; }, value = f => say(mine[f.id].value, f);
    const middle = f => { const m = groupOf(f, k.size).median; return m === null || m === undefined ? "" : " (midten " + plain(m, f) + ")"; };
    const before = f => { const y = String(Number(f.year) - 1), v = mine[f.id].years[y]; return v === undefined ? "" : ", mot " + plain(v, f) + " i " + y + thenNumber(mine[f.id], y); };
    const rows = [], result = given("driftsresultat"), saved = given("sparepenger"), debt = given("gjeld"), robek = page && page.robek && page.robek.listed ? page.robek : null;   // only a kommune that is in the register is told of it (the owner, 26 Dec 2026)
    if (result || robek) {
      const n = result ? mine[result.id].value : null;
      rows.push(["Økonomien", result ? (n < 0 ? "Underskudd" : "Overskudd") + " på driften: " + plain(Math.abs(n), result) + " prosent av inntektene i " + result.year + "." : null,
        [result && mine[result.id].years[String(Number(result.year) - 1)] !== undefined ? "Året før" + thenNumber(mine[result.id], String(Number(result.year) - 1)) + " var netto driftsresultat " + say(mine[result.id].years[String(Number(result.year) - 1)], result) + ". " : "",
          saved ? "Sparepengene er " + value(saved) + " av inntektene" + middle(saved) + (debt ? ", og gjelden er " + value(debt) + middle(debt) : "") + ". " : "",
          robek ? "Kommunen sto i ROBEK, statens register over kommuner med økonomi i ubalanse, " + day(robek.as_of) + ". " : ""],
        [result ? cell(result, code, mine[result.id]) : null, robek ? outside(robek.register_url, "Se registeret") : null, link(at(code, "okonomi"), "Mer om økonomien")]]);
    }
    const people = (...which) => peopleOf(page, ...which);
    const now = people("all", "registered"), then = people("all", "MMMM", "2040"), old = people("80+", "registered"), older = people("80+", "MMMM", "2040"), young = people("6-15", "registered"), younger = people("6-15", "MMMM", "2040");
    if (now && then) rows.push(["Innbyggerne", number(now.residents) + " innbyggere ved starten av " + now.year + ". SSB regner med " + number(then.residents) + " i 2040.",
      [old && older ? "80 år og eldre: fra " + number(old.residents) + " til " + number(older.residents) + ". " : "", young && younger ? "Barn 6 til 15 år: fra " + number(young.residents) + " til " + number(younger.residents) + ". " : "", "Framskrivingen er hovedalternativet, og den er usikker."],
      [outside("https://www.ssb.no/statbank/table/07459", "Se innbyggerne hos SSB"), outside("https://www.ssb.no/statbank/table/14746", "Se framskrivingen"), link(at(code, "befolkning-og-levekar"), "Mer om befolkningen")]]);
    const g = page && page.state_grants;
    if (g) rows.push(["Pengene fra staten", million(g.rammetilskudd) + " i rammetilskudd i " + g.year + ".", ["Det er " + million(Math.abs(g.change)) + (g.change < 0 ? " mindre" : " mer") + " enn regjeringen foreslo i oktober. Sjekk at budsjettet deres bygger på det nye tallet."],
      [outside(g.annex_url, "Se tallet i rundskriv " + g.circular), link("kommune/" + enc(code), "Hva endringen kommer av")]]);
    const jobs = given("arbeidsplasser"), work = given("sysselsatte"), fresh = given("nye-foretak");
    if (jobs || work) rows.push(["Arbeid og næring", jobs ? "For hver 100 innbyggere i arbeid er det " + plain(mine[jobs.id].value, jobs) + " arbeidsplasser i kommunen." : value(work) + " av innbyggerne 15 til 74 år er i arbeid.",
      [jobs && work ? value(work) + " av innbyggerne 15 til 74 år er i arbeid" + before(work) + ". " : "", fresh ? "I " + fresh.year + " kom det " + plain(mine[fresh.id].value, fresh) + " nye foretak per 1 000 innbyggere" + middle(fresh) + "." : ""],
      [cell(jobs || work, code, mine[(jobs || work).id]), link(at(code, "naering"), "Mer om næring og arbeid")]]);
    const asked = (page ? page.outlook || [] : []).filter(m => m.topic === "preparedness"), answered = asked.filter(m => givenOf(m).text !== null), look = asked.filter(speaksTo);
    if (asked.length) rows.push(["Beredskapen", !answered.length ? "Kommunen svarte ikke på DSBs undersøkelse om beredskap i " + givenOf(asked[0]).period + "." : look.length ? several(look.length, "svar", "svar") + " av " + number(asked.length) + " bør dere se nærmere på." : "Ingen av svarene til DSB peker på noe som mangler.",
      [look.length ? "Det gjelder: " + listed(look.map(m => "«" + m.label + "»")) + ". " : "", "Svarene er kommunens egne, fra " + givenOf(asked[0]).period + ". De sier ikke hvor godt dere ville klart en krise. ", answered.length ? ["KI har koblet svarene til paragrafene og rådene, og det avgjør hvilke vi peker på. ", notReviewed()] : ""],
      [outside(asked[0].page, "Se undersøkelsen hos DSB"), link(at(code, READY_TOPIC), "Mer om farer og beredskap")]]);
    const weather = id => { const m = (page ? page.outlook || [] : []).find(x => x.id === id); return m && (givenOf(m).value !== null || givenOf(m).text) ? m : null; }, wet = weather("climate-rain-allowance"), sea = weather("climate-sea-level"), warm = weather("climate-temperature");
    if (warm || wet || sea) rows.push(["Klimaet", warm ? "Det kan bli " + number(givenOf(warm).value) + " grader varmere mot slutten av århundret." : "Dere må planlegge for mer kraftig regn.",
      [wet ? "Planlegg med " + climateValue(wet, givenOf(wet)) + " mer vann i kraftig regn. " : "", sea ? "Havet kan stige " + number(givenOf(sea).value) + " centimeter fram mot 2100. " : "", "Tallene er regnet ut for høye utslipp i verden, og er ikke målt."],
      [outside(givenOf(warm || wet || sea).url || (warm || wet || sea).page, "Se klimaprofilen"), link(at(code, "klima-og-natur"), "Mer om klima og natur")]]);
    const held = whole.topics.flatMap(t => t.figures).filter(f => has(f, mine) && mine[f.id].place), out = held.filter(f => OUT.includes(mine[f.id].place)), most = whole.topics.map(t => ({ t, n: standing(t, mine, OUT).length })).filter(r => r.n).sort((a, b) => b.n - a.n);
    if (held.length) rows.push(["Tjenestene", number(out.length) + " av " + number(held.length) + " tall skiller seg klart ut fra kommuner på samme størrelse.", [mostWords(most)], [jumpTo("temaer", "Se tema for tema")]]);
    return rows;
  }
  // The themes with the most, three at most, and only where they have more than the next one: with a tie no theme has the most (issue #1030).
  function mostWords(rows) {
    const said = n => listed(rows.slice(0, n).map(r => lower(r.t.label) + " (" + number(r.n) + ")")) + ". ", first = [3, 2, 1].find(n => rows.length > n && rows[n - 1].n > rows[n].n);
    return !rows.length ? "" : rows.length <= 3 ? "Det gjelder " + said(3) : first ? "Flest gjelder " + said(first) : "De er spredt på " + number(rows.length) + " temaer. ";
  }
  const jumpTo = (id, words) => el("button", { type: "button", onclick: () => { const to = document.getElementById(id); to.scrollIntoView(); to.focus({ preventScroll: true }); } }, words);
  const status = rows => el("section", { class: "group fv-short", id: "status-na", tabindex: "-1" }, el("h2", { class: "small" }, "Status nå"),
    el("dl", { class: "fv-status" }, rows.map(([name, first, more, links]) => el("div", {}, el("dt", {}, name), el("dd", {}, first ? el("strong", {}, first) : null, el("p", {}, more), el("p", { class: "fv-links" }, links.filter(Boolean).map((l, i) => [i ? " · " : "", l])))))),
    el("p", { class: "soft" }, "«Midten» er den midterste kommunen på samme størrelse. Høyt eller lavt er verken bra eller dårlig i seg selv. Et program har hentet tallene fra kildene."));

  // What to look into. The rule stands on the page: the register first, then what the law asks for, then figures among the highest or lowest, those that are new there before the others.
  // One figure for each topic: one a question is written for where the topic has such a figure, else the first that is new there, else the first. A large change in the number of old people or of children towards 2040 comes before them:
  // it is seen only when SSB's projection is held beside the services, and the topic's own figure stands in the same row.
  const COMING = [{ topic: "omsorg", group: "80+", who: "innbyggere 80 år og eldre", title: "flere på 80 år og eldre", met: p => p >= 25 }, { topic: "skole", group: "6-15", who: "barn 6 til 15 år", title: "færre barn", met: p => p <= -10 }];
  const comingOf = (whole, page) => COMING.map(c => ({ ...c, t: whole.topics.find(t => t.id === c.topic), now: peopleOf(page, c.group, "registered"), then: peopleOf(page, c.group, "MMMM", "2040") }))
    .filter(c => c.t && c.now && c.then && c.now.residents > 0 && c.met(percent(c.now.residents, c.then.residents)));
  function pickedOf(whole, k) {
    const mine = k.figures, fresh = f => mine[f.id].place_before && mine[f.id].place_before !== mine[f.id].place, side = f => mine[f.id].place === "highest" ? "high" : "low";
    const best = whole.topics.map((t, i) => { const out = standing(t, mine, OUT), asked = out.filter(f => f.ask[side(f)] && kiMarked(f.ask[side(f)])), from = asked.length ? asked : out; return { t, i, n: out.length, f: from.find(fresh) || from[0] }; }).filter(r => r.f);
    return best.sort((a, b) => fresh(b.f) - fresh(a.f) || b.n - a.n || a.i - b.i);
  }
  function watch(whole, k, page, code, compared) {
    const mine = k.figures, items = [], robek = page && page.robek, asked = (page ? page.outlook || [] : []).filter(m => m.topic === "preparedness"), byLaw = asked.filter(m => speaksTo(m) && speaksTo(m).kind === "law");
    if (robek && robek.listed) items.push(el("li", {}, el("h3", {}, "Kommunen står i ROBEK"), el("p", {}, "Da må staten godkjenne lån, og økonomien må tilbake i balanse. ", link("kommune/" + enc(code), "Se hvorfor, og hva loven krever"), ".")));
    if (byLaw.length) items.push(el("li", {}, el("h3", {}, "Beredskap: " + several(byLaw.length, "svar", "svar") + " gjelder noe loven ber om"), el("ul", {}, byLaw.map(m => el("li", {}, m.label + ": ", el("strong", {}, givenOf(m).text), ". ", sentenceOf(speaksTo(m))))),
      el("p", { class: "soft" }, "KI har koblet svaret til paragrafen. ", notReviewed(), " Spør om det er rettet siden undersøkelsen. ", link(at(code, READY_TOPIC), "Se alle svarene"), ".")));
    const best = pickedOf(whole, k), coming = comingOf(whole, page), ahead = coming.map(c => ({ t: c.t, f: (best.find(r => r.t === c.t) || {}).f || null }));
    coming.forEach((c, i) => { const p = percent(c.now.residents, c.then.residents), f = ahead[i].f;
      items.push(el("li", {}, el("h3", {}, link(at(code, c.t.id), c.t.label), ": " + c.title), el("p", {}, "SSB regner med ", el("strong", {}, number(Math.abs(p)) + " prosent " + (p < 0 ? "færre" : "flere")), " " + c.who + " i 2040: fra " + number(c.now.residents) + " i " + c.now.year + " til " + number(c.then.residents) + ". ", outside("https://www.ssb.no/statbank/table/14746", "Se framskrivingen"), "."),
        f ? el("p", {}, "Se det sammen med dette: " + lower(f.label) + ", ", el("strong", {}, say(mine[f.id].value, f)), " i " + f.year + ". Det er " + PLACE[mine[f.id].place] + " kommuner på samme størrelse. I den midterste er det " + plain(groupOf(f, k.size).median, f) + ". ", cell(f, code, mine[f.id]), ".") : null)); });
    const picked = best.filter(r => !coming.some(c => c.t === r.t)).slice(0, MOST - items.length);
    for (const { t, f } of picked) {
      const own = mine[f.id], group = groupOf(f, k.size), new_ = own.place_before && own.place_before !== own.place, people = k.residents;
      items.push(el("li", {}, el("h3", {}, link(at(code, t.id), t.label), ": " + lower(f.label)), el("p", {}, el("strong", {}, say(own.value, f)), " i " + f.year + ". Det er " + PLACE[own.place] + " kommuner på samme størrelse. I den midterste er det " + plain(group.median, f) + "."),
        el("p", {}, new_ ? "Dette er nytt: Året før" + thenNumber(own, String(Number(f.year) - 1)) + " var det " + PLACE[own.place_before] + ". " : own.place_before ? "Slik var det også året før" + thenNumber(own, String(Number(f.year) - 1)) + ". " : "",
          /^brukt-/.test(f.id) && people ? "Forskjellen til den midterste er om lag " + millions(Math.abs(own.value - group.median) * people / 1000) + " millioner kroner i året. Det har vi regnet ut. Det sier ikke hva dere kan kutte. " : "", cell(f, code, own), ".")));
    }
    const rule = el("details", { class: "more" }, el("summary", {}, "Slik er de valgt"), el("p", {}, "Et program velger etter en fast regel, og høyst " + number(MOST) + ": først om kommunen står i ROBEK, så svar om beredskap der loven ber om noe mer, så om SSB regner med minst 25 prosent flere på 80 år og eldre eller minst 10 prosent færre barn i 2040, så tall som er høyere eller lavere enn i ni av ti kommuner på samme størrelse. Tall som er nye der siden året før, kommer først, og så temaene med flest slike tall. Vi tar ett tall fra hvert tema. Har temaet flere, tar vi et tall KI har skrevet et spørsmål til, når det finnes. Et tall uten spørsmål kommer også med. Regelen vet ikke hva som er viktigst hos dere."), el("p", {}, compared));
    const all = [...ahead, ...picked];
    return { picked: all, node: el("section", { class: "group", id: "se-pa", tabindex: "-1" }, el("h2", { class: "small" }, "Dette bør du se på"), items.length ? el("ol", { class: "fv-watch" }, items) : el("p", {}, "Ingen tall skiller seg klart ut, og ingen svar om beredskap peker på noe loven ber om. Se tema for tema lenger ned."), rule), asks: questions(all.map(r => r.f).filter(Boolean), mine).filter(Boolean) };
  }

  // What the kommune can do: one way to go for each of the topics that stand out, and what others have done.
  function chances(whole, picked, others, code) {
    const chosen = [...new Set([...picked.map(r => r.t), ...CHANCES_ELSE.map(id => whole.topics.find(t => t.id === id)).filter(Boolean)])].map(t => ({ t, w: t.ways.filter(kiMarked).find(w => w.id === "anew") })).filter(r => r.w).slice(0, TOPICS_SHOWN);
    const makers = [...new Set(chosen.map(r => r.w.mark))], seen = whole.topics.find(t => chosen.some(r => r.t === t) && ideasOf(t, others, 1));
    return [makers.map((mark, i) => { const own = chosen.filter(r => r.w.mark === mark);
      return kiBlock("proposal", own[0].w, { id: i ? null : "muligheter", about: "til muligheter" }, el("h2", {}, "Muligheter"), el("p", { class: "soft" }, "Én måte å gjøre arbeidet på en ny måte på for hvert av temaene over. Forslagene er skrevet for alle kommuner, og ikke ut fra deres egne saker. Rekkefølgen er ikke en rangering. Be om tall fra egen kommune før dere velger."),
        own.map(({ t, w }) => el("article", { class: "fv-way" }, el("h3", {}, t.label), w.what.map(c => el("p", {}, c.text, " ", lawRefs([c]))), el("h4", {}, "For"), claimList(w.for), el("h4", {}, "Mot"), claimList(w.against),
          el("p", {}, link(at(code, t.id), t.ways.length > 1 ? "Se " + number(t.ways.length - 1) + (t.ways.length === 2 ? " vei til" : " veier til") + ", og hva kommunestyret bestemmer" : "Se hva kommunestyret bestemmer"))))); }),
      seen ? ideasOf(seen, others, 3) : null].flat();
  }

  // ---- hazards, climate, preparedness and crises, on the page for the topic of preparedness -------------------
  // The names of DSB's scenarios are DSB's own, from the list of contents, and the number is the page.
  const CRISES = "https://dsb.no/siteassets/rapporter-og-publikasjoner/rapporter/analyser-av-krisescenarioer-2019.pdf";
  const SCENARIOS = [["Vær, natur og sykdom", [["Storm i indre Oslofjord", 38], ["Flom i Lågen og Glomma", 44], ["Regnflom i by", 48], ["Fjellskred i Åknes", 56], ["Kvikkleireskred i by", 60], ["Tre samtidige skogbranner", 84], ["Jordskjelv i by", 110], ["Langvarig vulkanutbrudd på Island", 100], ["Solstorm", 92],
    ["Pandemi i Norge", 68], ["Matbåren smitte", 72], ["Sykdomsutbrudd med antibiotikaresistente bakterier", 76]]],
    ["Ulykker og svikt i det vi trenger", [["Langvarig strømrasjonering", 162], ["Legemiddelmangel", 170], ["Global svikt i produksjonen av korn", 166], ["Brann i tunnel", 154], ["Brann i oljehavn i by", 120], ["Gassutslipp fra industrianlegg", 124], ["Skipskollisjon på Vestlandskysten", 150], ["Olje- og gassutblåsning", 140], ["Atomulykke", 132]]],
    ["Angrep og vold", [["Terrorangrep i by", 178], ["Skoleskyting", 186], ["Digitalt angrep mot finansiell infrastruktur", 200], ["Digitalt angrep mot ekom-infrastruktur", 204]]]];
  const crises = () => el("section", { class: "group", id: "kriser" }, el("h2", { class: "small" }, "Kriser DSB har tenkt gjennom"),
    el("p", {}, "DSB har beskrevet 25 alvorlige hendelser og hva de kan føre til. De er tenkte tilfeller, ikke varsler. Bruk listen til å spørre: ", el("strong", {}, "Hvilke av disse kan ramme oss, og er de med i analysen og planen vår?")),
    el("div", { class: "fv-crises" }, SCENARIOS.map(([group, rows]) => el("div", {}, el("h3", {}, group), el("ul", {}, rows.map(([name, page]) => el("li", {}, outside(CRISES + "#page=" + page, name))))))),
    el("p", { class: "soft" }, "Kilde: ", outside(CRISES, "DSB, Analyser av krisescenarioer 2019"), ". Inndelingen i tre er vår. Sikkerhetspolitisk konflikt er omtalt i rapporten uten et eget tilfelle."));
  // The map file is made once a week and can be missing. A lost request is said as one, and a missing file is never told as no danger.
  async function hazards(code, name) {
    let k = null, lost = false;
    try { k = await hazardMap.one(code); } catch (error) { if (!error || !error.failed) throw error; lost = true; }
    return el("section", { class: "group", id: "farer" }, el("h2", { class: "small" }, "Flom, skred og stormflo"), k ? hazardMap.summary(k)
      : el("p", {}, lost ? "Vi fikk ikke hentet farekartet nå. Last siden på nytt for å prøve igjen." : "Vi har ikke laget farekartet for " + name + " ennå. Det betyr ikke at det er trygt overalt. Du kan se sonene hos NVE så lenge."),
      el("p", {}, k ? link("farekart/" + enc(code), "Åpne kartet over " + name) : outside("https://temakart.nve.no/", "Åpne NVEs kart"), k ? null : [" · ", link("farekart", "Om farekartet")]));
  }
  async function dangers(code, name, page) {
    const outlook = page ? page.data.outlook : null;
    return [await hazards(code, name), preparednessOf(outlook, name), climateOf(outlook, name, page ? page.provenance : []), crises()].filter(Boolean);
  }
  return { rowsOf, status, watch, chances, dangers, crises, READY_TOPIC };
})();
