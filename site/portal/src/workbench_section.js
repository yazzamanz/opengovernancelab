// ---- the workbench for one who writes rules (issue #161): from one section to a chapter on alternatives and consequences ------------
// #arbeidsbenk/paragraf finds the section, #arbeidsbenk/paragraf/<section> is the workbench. The headings are the six questions of
// utredningsinstruksen. The page fills in what the data holds and leaves the rest open in words; it never asks for the text of a new rule
// and never says what a change will cost. What AI says for and against each kind of alternative is the same for every section and comes
// from the build (/v1/change-alternatives). For a few much cited sections AI has written what an alternative could be there
// (/v1/sections/{id}/change-alternatives), and that stands in its place. Beside it stands what the data holds of this one.
const sectionReport = (() => {
  const FACT = "Fakta", FOUND = "Funnet av et program", SUM = "Regnestykke fra Forvaltningstvilling Norge", DUTY = "Mulig plikt, ikke validert", READ = "Analyse fra KI", PROPOSAL = "Forslag fra KI", OWN = "Vår tekst";
  const WAYS = [["same", "Ingen endring"], ["change", "Endre regelen"], ["guidance", "Veiledning"], ["money", "Penger"], ["agreement", "Avtale med kommunene"], ["narrower", "En smalere regel"]];
  const NAMED = 30, MANY = 20;   // so many names in one sentence of the text, and so many kommuner before a spread is worked out
  const SAME_FOR_ALL = "Det KI har skrevet om for og mot, er det samme for alle paragrafer, og er skrevet for regler som gjelder kommuner.";
  // Whose the words on the alternatives are: written for this section, or the same for every one.
  const saidOf = m => {
    const own = m.texts.filter(t => t.what).map(t => "«" + WAYS.find(w => w[0] === t.id)[1] + "»"), rest = m.texts.some(t => !t.what);
    return !own.length ? SAME_FOR_ALL : "Under " + joined(own) + " har KI skrevet for nettopp denne paragrafen." + (rest ? " Resten av det KI har skrevet om for og mot, er det samme for alle paragrafer, og er skrevet for regler som gjelder kommuner." : "");
  };
  // What is written for the section stands in place of what is the same for all.
  const withOwn = (general, own) => [...own, ...general.filter(t => !own.some(o => o.id === t.id))];
  const ONE = { forskrifter: "forskrift med hjemmel i paragrafen", henvisninger: "sted i regelverket som viser til paragrafen", skjemaer: "skjema med paragrafen som hjemmel", eos: "EU-rettsakt paragrafen lenker til", tjenester: "tjeneste KI har koblet til paragrafen", plikter: "mulig plikt for kommunen i paragrafen",
    lovforslag: "lovforslag der regjeringen forklarer paragrafen", forarbeider: "innstilling fra Stortinget som omtaler paragrafen", veiledning: "side med rundskriv og veiledning om paragrafen", dommer: "dom som omtaler paragrafen" };
  const LAW_DATA = "Gjeldende lover og sentrale forskrifter, åpne data";
  const filled = text => text.trim() !== "";
  const once = (rows, key) => rows.filter((r, i) => rows.findIndex(x => key(x) === key(r)) === i);
  const count = (n, one, many) => number(n) + " " + (n === 1 ? one : many);
  const listed = words => (words.length > NAMED ? [...words.slice(0, NAMED), number(words.length - NAMED) + " til"] : words).join("; ");   // a name often has a comma in it
  const joined = words => words.length < 2 ? words.join("") : words.slice(0, -1).join(", ") + " og " + words[words.length - 1];
  // `read` is the day the build fetched SSB's figures, as the answer's own sources give it (ssbDays in core.js); only without one does the text say that the day is unknown (issues #1012 and #1506).
  const table = (id, title, year, read) => ({ publisher: "SSB", title: "Tabell " + id + ": " + title, url: "https://www.ssb.no/statbank/table/" + id, date: "Tall for " + year + ". " + (read ? "Hentet fra SSB " + read : "Vi vet ikke hvilken dag tallet ble hentet") });
  const makerOf = r => ({ generated_by: r.generated_by, written_on: r.written_on || r.read_on || r.drafted, review_status: r.review_status || "unreviewed" });
  const madeBy = by => by.generated_by.model + " " + by.generated_by.version + ", " + day(by.written_on);
  const byMaker = rows => [...rows.reduce((all, r) => { const by = makerOf(r), key = JSON.stringify(by); if (!all.has(key)) all.set(key, { by, rows: [] }); all.get(key).rows.push(r); return all; }, new Map()).values()];
  // Half of the kommuner lie between the two figures. Null where too few have one.
  function middleHalf(rows) {
    const values = rows.map(r => r.net_kroner_per_resident).filter(v => v !== null && v !== undefined).sort((a, b) => a - b), at = q => Math.round(values[Math.round((values.length - 1) * q)] / 100) * 100;
    return values.length < MANY ? null : { of: values.length, low: at(.25), high: at(.75) };
  }

  // The shared answer adds up every service AI has tied to the section, the list below it the service areas. A reader who sees two sums is told why.
  const TWO_SUMS = "Beløpet i listen gjelder tjenesteområdene paragrafen er koblet til. Svaret over regner med alle tjenestene KI har koblet til paragrafen. Derfor kan beløpene være ulike.";
  const twoSums = m => { const cost = m.layers.find(l => l.id === "kostnad"); return cost && cost.lead && !cost.ofServices ? el("p", { class: "soft" }, TWO_SUMS) : null; };
  // What AI tied a service to, and what it went by: few are read from the section itself. `whole` is the word for the law or the regulation.
  const TIED = {
    section: () => "paragrafen ut fra teksten i den",
    duty: () => "paragrafen ut fra plikten i den",
    named: () => "paragrafen ut fra overskriften",
    chapter: (t, whole) => "kapitlet" + (t.chapter_title ? " «" + t.chapter_title + "»" : "") + ", ikke til paragrafen selv",
    document: (t, whole) => "hele " + whole + ", ikke til paragrafen selv",
    place: (t, whole) => "kapitlet eller " + whole + ", ikke til paragrafen selv",
  };
  const AROUND = ["chapter", "document", "place"];
  // The services of the shared answer (consequence.js), so that the list never says less than the answer over it. `ties` are those of
  // /v1/sections/{id}/services, which say whether a service that is not read from the section came by its chapter or the whole document.
  const servicesOf = (services, ties) => services.map(s => {
    const own = s.sections[0], tie = own.by === "place" && (ties || []).find(t => t.service_type_id === s.id && t.via !== "section");
    return { id: s.id, label: s.label, recipients: s.recipients, via: tie ? tie.via : own.by, chapter_title: tie ? tie.chapter_title : null, generated_by: own.generated_by, written_on: own.written_on };
  });
  // Everything the data holds of the section, one layer at a time. A layer has `n`, how many; `says`, its statements for the text; `short`, the
  // same without the names, to stand beside an alternative; `rows`, the list it opens; `by`, on a statement AI has made; and `none`, what is
  // said when nothing was found. A layer the build does not have (null in `d`) says that, and never that there is nothing.
  function matterOf(d) {
    const s = d.section, doc = s.document, name = docName(doc.title, doc.short_title) + " " + sectionHead(s.number), asOf = d.asOf || {}, cut = v => v ? v.slice(0, 10) : null, laws = cut(asOf.laws), regulations = cut(asOf.regulations), dated = of => { const on = String(of).startsWith("law:") ? laws : regulations; return on ? "Slik teksten sto " + day(on) : "Vi vet ikke hvilken dag teksten ble hentet"; };
    const here = { publisher: "Lovdata", title: name, url: s.lovdata_url || doc.eli || "https://api.lovdata.no/", date: dated(doc.id) };
    const data = { publisher: "Lovdata", title: LAW_DATA, url: "https://api.lovdata.no/", date: laws ? "Lovene slik de sto " + day(laws) + (regulations ? ", forskriftene slik de sto " + day(regulations) : "") : "Vi vet ikke hvilken dag filene ble hentet" };
    const register = { publisher: "Brønnøysundregistrene", title: "Oppgaveregisteret, alle skjemaene", url: "https://data.brreg.no/oppgaveregisteret/oppslag/", date: d.registerAsOf ? "Slik registeret sto " + day(cut(d.registerAsOf)) : "Vi vet ikke hvilken dag registeret ble lest" };
    // A text that names only the first says where the rest are: the page of the section has them all (issue #1030)
    const listedHere = words => listed(words) + (words.length > NAMED ? " (hele listen: " + PORTAL + "#section/" + enc(s.id) + ")" : "");
    const layers = [], add = (id, title, held, build) => layers.push({ id, title, one: ONE[id] || title, n: null, rows: [], says: [], short: [], named: id === "kostnad" ? "brukere og kostnad" : "", none: "Vi har ikke data om dette nå: " + title + ".", ...(held === null || held === undefined ? {} : build(held)) });
    const st = (label, text, refs, by) => ({ label, text, refs, ...(by ? { by } : {}) });
    const from = r => docName(r.from_document_title, r.from_document_short_title) + (r.from_section_number ? " " + sectionHead(r.from_section_number) : ""), documents = rows => once(rows, r => r.from_document_id), title = r => docName(r.from_document_title, r.from_document_short_title);
    add("forskrifter", "forskrifter med hjemmel i paragrafen", d.incoming, all => { const rows = documents(all.filter(issuedUnder)), words = all.filter(basisInText), short = rows.length ? [st(FACT, count(rows.length, "forskrift oppgir", "forskrifter oppgir") + " paragrafen som hjemmel.", [data])] : [];
      return { n: rows.length, short, rows: [...rows.map(r => ({ text: title(r), hash: "document/" + enc(r.from_document_id) })), ...once(words, from).map(r => ({ text: from(r), sub: "har ordene «hjemmel i» ved paragrafen", hash: r.from_section_id ? "section/" + enc(r.from_section_id) : "document/" + enc(r.from_document_id) }))],
        names: true, says: [...(rows.length ? [st(FACT, count(rows.length, "forskrift oppgir", "forskrifter oppgir") + " paragrafen som hjemmel: " + listedHere(rows.map(title)) + ".", [data])] : []), ...(words.length ? [st(FOUND, "Ordene «hjemmel i» står også ved paragrafen i " + listed(once(words, from).map(from)) + ". Les stedene for å se om de hviler på paragrafen.", [data])] : [])],
        none: "Ingen forskrift i dataene oppgir paragrafen som hjemmel. Lokale forskrifter er ikke med." }; });
    add("henvisninger", "steder i regelverket som viser til paragrafen", d.incoming, all => { const rows = all.filter(r => r.type === "HENVISER_TIL"), places = once(rows, r => r.from_section_id || r.from_document_id), docs = documents(rows), start = count(places.length, "sted", "steder") + " i " + count(docs.length, "lov eller forskrift", "lover og forskrifter") + " viser til paragrafen";
      return { n: places.length, names: true, short: places.length ? [st(FACT, start + ".", [data])] : [], rows: places.map(r => ({ text: from(r), hash: r.from_section_id ? "section/" + enc(r.from_section_id) : "document/" + enc(r.from_document_id) })),
        says: places.length ? [st(FACT, start + ": " + listedHere(docs.map(title)) + ".", [data])] : [], none: "Ingen steder i dataene viser til paragrafen." }; });
    add("skjemaer", "skjemaer med paragrafen som hjemmel", d.forms, all => { const rows = once(all, r => r.form_id), start = count(rows.length, "skjema oppgir", "skjemaer oppgir") + " paragrafen som hjemmel";
      return { n: rows.length, names: true, short: rows.length ? [st(FACT, start + ".", [register])] : [], rows: rows.map(r => ({ text: r.form_title, sub: r.owner_name, hash: "form/" + enc(r.form_id) })), says: rows.length ? [st(FACT, start + ": " + listedHere(rows.map(r => "«" + r.form_title + "» (" + r.owner_name + ")")) + ".", [register])] : [],
        none: "Ingen skjemaer i Oppgaveregisteret oppgir paragrafen som hjemmel." }; });
    const ofWhole = documentCarriesOut(doc, d.documentCarriesOut), source = { ...here, title: docName(doc.title, doc.short_title), url: doc.eli || here.url };   // said where the section itself links to none
    add("eos", "EU-rettsakter paragrafen lenker til", d.acts, rows => { const act = a => a.act.toUpperCase().replace(/\*$/, ""), carried = rows.filter(a => a.carries_out);
      return { n: rows.length, rows: rows.map(a => ({ text: act(a), sub: a.carries_out ? "paragrafen sier selv at den gjennomfører den" : "", hash: "eu-act/" + enc(a.act) })), short: [], says: rows.length ? [st(FACT, "Paragrafen lenker til " + listed(rows.map(act)) + "." + (carried.length ? " Den sier selv at den gjennomfører " + listed(carried.map(act)) + "." : ""), [here])] : [],
        none: "Paragrafen lenker ikke til noen EU-rettsakt. Det betyr ikke at endringen er uten betydning for EØS-reglene.", ofWhole: ofWhole && { says: st(FACT, ofWhole, [source]), document: doc } }; });
    const whole = String(doc.id).startsWith("law:") ? "loven" : "forskriften";
    add("tjenester", "tjenester KI har koblet til paragrafen", d.services, rows => { const tiedTo = t => TIED[t.via || "section"](t, whole), around = rows.filter(t => AROUND.includes(t.via)).length;
      const to = " KI har koblet til " + (!around ? "paragrafen" : (around < rows.length ? "paragrafen, kapitlet eller " : "kapitlet eller ") + whole);
      return { n: rows.length, short: [], title: "tjenester" + to, one: "tjeneste" + to, rows: rows.map(t => ({ text: t.label, sub: t.recipients || "", hash: "service-type/" + enc(t.id) })),
        says: [...new Set(rows.map(tiedTo))].flatMap(place => byMaker(rows.filter(t => tiedTo(t) === place)).map(g => ({ ...g, place }))).map((g, i) => st(READ, (i ? "KI har også koblet " : "KI har koblet ") + count(g.rows.length, "tjeneste", "tjenester") + " til " + g.place + ": " + listed(g.rows.map(t => t.label)) + ".", [here], g.by)),
        none: "KI har ikke koblet noen tjeneste til paragrafen. Listen over tjenester er ikke komplett." }; });
    // Without a service area with accounts, the cost is the one the shared answer gives for the services, in its own words.
    const ofServices = !(d.areas || []).some(a => a.cost_lines.length) && d.cost || null;
    if (ofServices) add("kostnad", "brukte " + (ofServices.own ? "kommunene" : "fylkeskommunene") + " netto på tjenestene", ofServices, cost => ({ n: cost.functions, ofServices: true, lead: cost.amount, says: [st(SUM, cost.text, cost.refs)], short: [st(SUM, (cost.own ? "Kommunene" : "Fylkeskommunene") + " brukte til sammen " + cost.amount + " netto på KOSTRA-funksjonene til tjenestene i listen.", cost.refs)],
        note: "Tallet er SSBs. KI har koblet tjenestene det gjelder. Ingen fagperson har validert koblingene." }));
    else add("kostnad", "brukte kommunene netto på tjenesteområdene", d.areas, areas => { const lines = areas.flatMap(a => a.cost_lines.map(l => ({ ...l, area: a }))), kostra = l => table("12367", "KOSTRA-regnskapet", l.year, d.read), says = [], short = [];
      for (const l of lines) {
        const half = middleHalf((d.spread || {})[l.id] || []), what = "«" + lineName(l) + "»", sum = st(SUM, "Kommunene brukte til sammen " + kroner(l.net) + " netto på " + what + " i " + l.year + ". Summen er for " + count(l.kommuner, "kommune", "kommuner") + ".", [kostra(l)]);
        says.push(sum);
        if (l.users && l.users_table) says.push(st(SUM, "SSB teller " + number(l.users) + " brukere i de samme kommunene i " + l.users_year + ". SSB kaller tallet «" + l.users_label + "».", [table(l.users_table.split(":").pop(), l.users_label, l.users_year, d.read)]));
        if (half && l.group_id) says.push({ ...st(SUM, "Regnet per innbygger " + groupWords(l.group_id) + " brukte halvparten av kommunene mellom " + number(half.low) + " og " + number(half.high) + " kroner på " + what + " i " + l.year + ". Resten brukte mindre eller mer.", [kostra(l)]), about: "spread", net: l.net });
      }
      const years = [...new Set(lines.map(l => l.year))], net = lines.reduce((n, l) => n + l.net, 0);
      if (years.length === 1 && lines.every(l => l.net !== null)) short.push(st(SUM, "Kommunene brukte til sammen " + kroner(net) + " netto på " + (areas.length === 1 ? "tjenesteområdet" : "tjenesteområdene") + " paragrafen er koblet til, i " + years[0] + ".", [kostra(lines[0])]));
      return { n: lines.length, lead: short.length ? kroner(net) : "", says, short, rows: areas.map(a => ({ text: a.label, sub: a.cost_lines.length ? "kommune for kommune" : "vi har ikke regnskapstall for området", hash: "service-area/" + enc(a.id) })),
        note: "Et beløp per innbygger er hele utgiften delt på innbyggerne i aldersgruppen, også når andre bruker tjenesten. Tallene gjelder hele tjenesteområdet i kommunenes regnskap, ikke paragrafen. Forvaltningstvilling Norge har koblet området til paragrafen, og ingen fagperson har validert koblingen. Tallene sier ikke hvorfor kommunene er ulike.",
        none: areas.length ? "Paragrafen er koblet til " + joined(areas.map(a => "«" + a.label + "»")) + ", men vi har ikke regnskapstall for det." : "Paragrafen er ikke koblet til et tjenesteområde med regnskapstall. Vi kan derfor ikke si hva kommunene bruker." }; });
    add("krav", "krav i rundskriv, funnet av KI", d.circulars, rows => { const of = (key, words) => { const n = rows.filter(r => r.stands_in === key).length; return n ? words(number(n)) : null; };
      return { n: rows.length, short: [], rows: rows.map(r => ({ text: r.asks, sub: "«" + r.quote + "»", url: r.read_from })), says: byMaker(rows).map((g, i) => st(READ, "KI har funnet " + number(g.rows.length) + " krav til kommunene i rundskriv som handler om paragrafen." + (i ? "" : " " + [of("law", n => n + " står også i loven"), of("sharper", n => n + " går lenger enn lovens ord"), of("circular", n => n + " fant KI ikke i loven"), of("elsewhere", n => n + " bygger på en annen lov"), of("models_differ", n => n + " er to KI-modeller uenige om")].filter(Boolean).join(", ") + "."),
        once(g.rows, r => r.circular_id).map(r => ({ publisher: r.issuer, title: r.circular_title, url: r.publisher_url, date: "Lest av KI " + day(r.read_on) })), g.by)), none: "KI har ikke funnet krav i rundskriv om paragrafen. Bare noen få rundskriv er lest." }; });
    add("plikter", "mulige plikter for kommunen i paragrafen", d.duties, rows => { const county = rows.length > 0 && rows.every(r => r.levels === "fylkeskommune"), said = [...new Set(rows.flatMap(r => r.statements.map(x => x.sentence)).filter(Boolean))];
      return { ...(county ? { title: "mulige plikter for fylkeskommunen i paragrafen", one: "mulig plikt for fylkeskommunen i paragrafen" } : {}), n: said.length, rows: [], short: said.length ? [st(DUTY, count(said.length, "setning", "setninger") + " i paragrafen har ord som «" + (county ? "fylkeskommunen" : "kommunen") + " skal».", [here])] : [], says: said.map(x => st(DUTY, "«" + x + "»", [here])),
        none: "Et program har ikke funnet ord som «kommunen skal» i paragrafen. Det betyr ikke at paragrafen er uten plikter." }; });
    add("forarbeider", "innstillinger fra Stortinget som omtaler paragrafen", d.prep, all => { const rows = once(all, r => r.url + r.act_id);
      return { n: rows.length, listed: false, short: [], rows: rows.map(r => ({ text: r.recommendation, sub: r.act_title || "", url: r.url })), says: rows.map(r => st(FOUND, r.recommendation + " omtaler paragrafen. " + (r.act_title ? "Den gjelder «" + r.act_title + "» av " + day(r.act_date) : "Den gjelder loven av " + day(r.act_date)) + (r.proposal ? ", som ble foreslått i " + r.proposal : "") + ".", [{ publisher: "Stortinget", title: r.recommendation, url: r.url, date: "Hentet da nettsiden ble bygget. Vi vet ikke hvilken dag" }])),
        none: "Vi fant ingen innstillinger fra Stortinget som omtaler paragrafen. Eldre forarbeider er ikke med." }; });
    add("lovforslag", "lovforslag der regjeringen forklarer paragrafen", d.bills, all => { const rows = once(all, r => r.url + r.act_id);
      return { n: rows.length, listed: false, short: [], rows: rows.map(r => ({ text: r.bill, sub: r.act_title || "", url: r.url })), says: rows.map(r => st(FOUND, "Regjeringen forklarte paragrafen i " + r.bill + ". " + (r.act_title ? "Forslaget ble til «" + r.act_title + "» av " + day(r.act_date) : "Forslaget ble til loven av " + day(r.act_date)) + ". Stortinget kan ha endret det regjeringen foreslo.", [{ publisher: r.ministry || "Regjeringen", title: r.bill, url: r.file_url + "#page=" + r.page, date: "Side " + r.page + " i PDF-en" }])),
        none: "Vi fant ingen merknad fra regjeringen om paragrafen. Lover fra før 2001 er ikke med, og ikke alle lovforslag er lest." }; });
    add("veiledning", "sider med rundskriv og veiledning om paragrafen", d.comments, all => { const rows = once(all, r => r.page_url), item = r => ({ publisher: r.issuer, title: r.rundskriv_title || r.heading, url: r.page_url, date: r.last_changed ? "Sist endret " + day(r.last_changed) : r.published ? "Datert " + day(r.published) : "Siden har ingen dato" });
      return { n: rows.length, listed: false, rows: rows.map(r => ({ text: r.heading, sub: r.issuer, url: r.page_url })), short: rows.length ? [st(FOUND, count(rows.length, "side", "sider") + " med rundskriv eller veiledning omtaler paragrafen alt i dag, fra " + joined([...new Set(rows.map(r => r.issuer))]) + ".", rows.map(item))] : [],
        says: rows.map(r => st(FOUND, r.issuer + " omtaler paragrafen i «" + r.heading + "».", [item(r)])), none: "Vi fant ingen rundskriv eller veiledning som omtaler paragrafen. Vi har ikke alle." }; });
    add("dommer", "dommer som omtaler paragrafen", d.rulings, rows => ({ n: rows.length, listed: false, short: [], rows: rows.map(r => ({ text: r.number + ": " + r.title, sub: r.court, url: r.url })), says: rows.map(r => st(FOUND, r.court + " omtaler paragrafen i " + r.number + ", «" + r.title + "».", [{ publisher: r.court, title: r.number, url: r.url, date: "Avsagt " + day(r.decided) }])), none: "Vi fant ingen dommer som omtaler paragrafen. Bare noen dommer fra Høyesterett er med." }));
    const layer = id => layers.find(l => l.id === id), cost = layer("kostnad").says, most = Math.max(0, ...(d.areas || []).flatMap(a => a.cost_lines.map(l => l.kommuner)));
    // What the data holds of this section that bears on each kind of alternative. Counts and sums only; it is for the reader to say which side they speak for.
    const widest = cost.filter(x => x.about === "spread").sort((a, b) => b.net - a.net).slice(0, 1);   // the largest expense stands for the rest, which are in the analysis
    const ground = { same: layer("kostnad").short, change: ["forskrifter", "henvisninger", "skjemaer"].flatMap(id => layer(id).short), guidance: layer("veiledning").short, money: widest,
      agreement: most ? [st(SUM, number(most) + " kommuner har regnskapstall for tjenestene. Skal avtalen gjelde hele landet, må alle kommunene være med.", [table("12367", "KOSTRA-regnskapet", d.areas.flatMap(a => a.cost_lines)[0].year, d.read)])] : [], narrower: layer("plikter").short };
    const rule = d.instruction ? { publisher: "Lovdata", title: "Utredningsinstruksen punkt 2-1", url: d.instruction, date: dated("forskrift:") } : null;
    // A later law with the very same name that is made and not in force: the reader should see it before proposing a change in the law of today. The name is the only sign, and the text says no more than that.
    const facts = [st(FACT, name + (sectionOwnTitle(s.number, s.title) ? " har overskriften «" + sectionOwnTitle(s.number, s.title) + "»." : " står i dataene."), [here])], next = d.later || null;
    if (next) facts.push(st(FACT, "En nyere lov har samme navn som loven paragrafen står i: " + citedAct(next.id.replace("law:", "lov/")) + ". Den er vedtatt, men er ikke i kraft i dataene våre.", [{ publisher: "Lovdata", title: next.title, url: next.eli || "https://api.lovdata.no/", date: dated(next.id) }]));
    return { id: s.id, name, own: sectionOwnTitle(s.number, s.title), dated, next, title: "Endring i " + lowerFirst(name), heading: sectionLabel(s.number, s.title), text: s.text || "", here, rule, facts, layers, ground, texts: [] };
  }
  const NO_GROUND = { same: "Vi har ikke tall for hva kommunene bruker på dette i dag.", change: "Vi fant ingen forskrifter, henvisninger eller skjemaer som bygger på paragrafen.", guidance: "Vi fant ingen rundskriv eller veiledning om paragrafen.", money: "Vi har ikke tall for forskjellene mellom kommunene.",
    agreement: "Vi har ikke tall for hvor mange kommuner det gjelder.", narrower: "Et program har ikke funnet ord som «kommunen skal» i paragrafen." };
  const empty = () => ({ v: 1, area: "", duties: [], problem: "", goal: "", change: "", principle: "", effects: "", conditions: "", out: [], skip: [], ways: Object.fromEntries(WAYS.map(([id]) => [id, { gives: "", costs: "" }])), own: { title: "", gives: "", costs: "" }, choice: "", why: "" });
  const alternativesOf = s => [...WAYS.map(([id, title]) => ({ id, title, own: s.ways[id], today: id === "same", detail: id === "change" ? s.change : "", on: !s.out.includes(id) })), { id: "own", title: s.own.title.trim(), own: s.own, on: !!s.own.title.trim() }];
  const OPEN = [["problem", "hva problemet er"], ["goal", "hva dere vil oppnå"], ["principle", "hvilke prinsipielle spørsmål tiltakene reiser"], ["effects", "hvor varige virkningene er, og hvem andre som blir berørt"], ["conditions", "hva som må være på plass for at tiltaket skal virke"]];
  const missingOf = (m, s) => [...OPEN.filter(([k]) => !filled(s[k])).map(([, what]) => what), ...(s.choice ? [] : ["hvilket tiltak dere anbefaler"])].map(what => "Må fylles ut av dere: " + what + ".");
  const textFor = (m, id) => m.texts.find(t => t.id === id) || null;
  const claimRefs = (c, m) => c.sections.map(x => ({ publisher: "Lovdata", title: docName(x.document_title, x.document_short_title) + " " + (/^kap/.test(x.section_number) ? "punkt " + x.section_number.replace(/^kap/, "") : sectionHead(x.section_number)), url: x.url || "https://api.lovdata.no/", date: m.dated(x.document_id) }));

  // The alternatives that are in the text: what AI says for and against, what the data holds of this section, and the reader's own reasons. The utreder's text and the one for Stortinget's adviser both use it.
  function tellWays({ sub, p, mine }, tell, m, alts, noGround) {
    for (const a of alts.filter(x => x.on)) {
      const at = "alt-" + a.id, t = textFor(m, a.id); sub(a.id === "own" ? "Vårt eget alternativ: " + a.title : a.title, at);
      if (filled(a.detail || "")) mine(", hva endringen går ut på", a.detail, at);
      if (t && t.what) for (const c of t.what) tell({ label: PROPOSAL, more: ", for denne paragrafen", text: c.text, refs: claimRefs(c, m), by: makerOf(t) }, at);
      if (t) for (const [side, word] of [["for", ", for"], ["against", ", mot"]]) for (const c of t[side]) tell({ label: PROPOSAL, more: word, text: c.text, refs: claimRefs(c, m), by: makerOf(t) }, at);
      if (m.ground[a.id]) { if (m.ground[a.id].length) for (const g of m.ground[a.id]) tell(g, at); else p(noGround[a.id], at); }
      if (filled(a.own.gives)) mine(", for", a.own.gives, at);
      if (filled(a.own.costs)) mine(", mot", a.own.costs, at);
      if (!t && !filled(a.own.gives) && !filled(a.own.costs)) p("Må fylles ut av dere: hva som taler for og mot.", at);
    }
  }
  function textOf(m, s, today) {
    const w = workbench.writer(m), { blocks, head, p, say, mine, made, list } = w, makers = new Map();
    const open = (key, more, at) => filled(s[key]) ? mine(more, s[key], at) : p("Må fylles ut av dere: " + OPEN.find(o => o[0] === key)[1] + ".", at);
    const tell = (st, at) => { if (st.by) makers.set(madeBy(st.by), 1); say(st, at); };
    const layer = id => { const l = m.layers.find(x => x.id === id), at = "l-" + id; if (s.skip.includes(id)) return; if (l.n) { for (const x of l.says) tell(x, at); if (l.note) p(l.note, at); } else { p(l.none, at); if (l.ofWhole) tell(l.ofWhole.says, at); } };
    blocks.push({ kind: "kind", text: "KONSEKVENSKAPITTEL (UTKAST)" }, { kind: "title", text: m.title, at: "saken" });
    made(today);
    const ai = blocks.length;
    if (m.rule) say({ label: FACT, text: "Overskriftene er de seks spørsmålene en utredning av statlige tiltak skal svare på.", refs: [m.rule] }, "saken");
    for (const f of m.facts) say(f, "saken");
    head("1. HVA ER PROBLEMET, OG HVA VIL VI OPPNÅ?", "problem");
    open("problem", ", problemet", "problem"); open("goal", ", målet", "problem");
    for (const id of ["lovforslag", "forarbeider", "dommer"]) layer(id);
    head("2. HVILKE TILTAK ER RELEVANTE?", "alternativer");
    p("Rekkefølgen er ikke en rangering." + (m.texts.length ? " " + saidOf(m) : ""), "alternativer");
    const alts = alternativesOf(s);
    tellWays(w, tell, m, alts, NO_GROUND);
    head("3. HVILKE PRINSIPIELLE SPØRSMÅL REISER TILTAKENE?", "prinsipp");
    open("principle", "", "prinsipp"); for (const id of ["plikter", "eos"]) layer(id);
    head("4. HVA ER DE POSITIVE OG NEGATIVE VIRKNINGENE AV TILTAKENE, HVOR VARIGE ER DE, OG HVEM BLIR BERØRT?", "virkninger");
    p("Listene viser hva som er koblet til paragrafen i dag. De viser ikke hva en endring vil føre til.", "virkninger");
    for (const id of ["forskrifter", "henvisninger", "skjemaer", "tjenester", "kostnad", "krav", "veiledning"]) layer(id);
    open("effects", "", "virkninger");
    head("5. HVILKET TILTAK ANBEFALES, OG HVORFOR?", "valg");
    const chosen = alts.find(a => a.id === s.choice && a.on);
    if (chosen) { blocks.push({ kind: "p", label: OWN, text: "Vi anbefaler «" + chosen.title + "».", at: "valg" }); mine(", begrunnelse", s.why, "valg"); }
    else { p("Må fylles ut av dere: hvilket tiltak dere anbefaler.", "valg"); if (filled(s.why)) mine(", begrunnelse", s.why, "valg"); }
    head("6. HVA ER FORUTSETNINGENE FOR EN VELLYKKET GJENNOMFØRING?", "forutsetninger");
    open("conditions", "", "forutsetninger");
    head("DETTE ER IKKE I DATAENE");
    p("Hva en ny regel vil koste."); p("Virkninger for enkeltpersoner, næringsliv, staten og fylkeskommunene, ut over skjemaene som er nevnt."); p("Hva endringen legger til de kravene kommunene har fra før, sett under ett."); p("Lokale forskrifter, og de fleste rundskriv.");
    const left = m.layers.filter(l => s.skip.includes(l.id));
    if (left.length) p("Dere har tatt ut disse listene: " + left.map(l => l.named || l.title).join("; ") + ".");
    head("USIKKERHET");
    if (makers.size) { p("Det som er merket «fra KI», er ikke validert av en fagperson."); blocks.splice(ai, 0, { kind: "p", text: "Tekst merket «fra KI» er skrevet av " + [...makers.keys()].join("; ") + ". Ingen fagperson har validert den." }); }
    p("Opplysninger kan mangle eller være endret. Kontroller kildene før teksten sendes videre.");
    return list();
  }
  return { WAYS, saidOf, withOwn, NO_GROUND, OPEN, matterOf, servicesOf, twoSums, empty, alternativesOf, missingOf, textFor, claimRefs, makerOf, byMaker, middleHalf, madeBy, filled, joined, count, tellWays, textOf };
})();

const draftList = (saved, at) => saved.length ? el("section", { class: "group" }, el("h2", { class: "small" }, "Utkast i denne nettleseren"), el("ul", { class: "list" }, saved.map(d => el("li", {}, link(at + enc(d.matter), d.name || d.matter), el("div", { class: "soft" }, "Sist endret " + day(d.saved)))))) : null;

// Finding the section: by its citation, or among the drafts the browser has.
async function sectionBenchHome(says) {
  const movedOn = pageWatch();
  const areas = await api("/service-areas").catch(notThere), starts = sectionsWithAccounts(areas ? areas.data : []);
  if (movedOn()) return;
  const saved = workbench.drafts("paragraf");
  visit("Arbeidsbenk: paragrafer");
  show(el("p", { class: "overline" }, "Arbeidsbenk · Regelutvikling"), el("h1", { class: "small" }, "Hvilken regel skal dere utrede?"), says ? el("p", { class: "note" }, says) : null,
    el("p", { class: "lead" }, "Velg en paragraf. Du får hva som er koblet til den, alternativer til en ny regel, og et utkast til konsekvenskapittel du kan lime inn i høringsnotatet."), sectionFinder("Hvilken paragraf vil dere endre?", "arbeidsbenk/paragraf/"),
    draftList(saved, "arbeidsbenk/paragraf/"),
    starts.length ? el("section", { class: "group" }, el("h2", { class: "small" }, "Paragrafer vi også har kommunenes regnskap for"), el("p", { class: "soft" }, "Koblingen mellom paragraf og tjenesteområde er ikke validert."),
      el("ul", { class: "list" }, starts.map(l => el("li", {}, link("arbeidsbenk/paragraf/" + enc(l.section_id), docName(l.document_title, l.document_short_title) + " " + sectionLabel(l.section_number, l.section_title)))))) : null,
    el("p", {}, link("lab", "Vil du bare se hva som er koblet til en paragraf? Bruk lovlaben")));
  foot(areas);
}

const INSTRUCTION = "section:2016-02-19-184:kapittel-2-kapittel-1";   // the six questions of utredningsinstruksen
// The section with everything the data holds around it, for the workbenches that start from one. `texts` is where its own AI text is. Null when no section has the id.
// Only a law can have a later one with its name; a regulation is not asked about.
const laterLaw = async doc => doc.id.startsWith("law:") ? api("/documents/" + enc(doc.id) + "/later-law").catch(notThere) : null;
async function sectionMatter(id, texts) {
  const path = "/sections/" + enc(id), get = of => api(path + "/" + of).catch(notThere), body = await api(path).catch(notThere);
  if (!body) return null;
  const [incoming, forms, acts, rests, services, areas, circulars, duties, prep, comments, rulings, bills, written, instruction, later] = await Promise.all([all(path + "/referred-by"), formsOn(path + "/forms"), get("eu-acts"), consequence.facts({ sections: [id], name: "paragrafen" }).catch(notThere), get("services"), get("service-areas"), get("circular-requirements"), formsOn(path + "/duties"), get("preparatory-works"), get("comments"), get("court-decisions"), get("bill-remarks"), api(texts).catch(notThere), api("/sections/" + enc(INSTRUCTION)).catch(notThere), laterLaw(body.data.document)]);
  const lines = areas ? areas.data.flatMap(a => a.cost_lines.map(l => [a.id, l.id])) : [], rows = await Promise.all(lines.map(([area, line]) => everyRow("/service-areas/" + enc(area) + "/kommuner", { line }).then(r => r.data).catch(notThere))), of = x => x ? x.data : null, at = forms && forms.provenance.find(p => String(p.source).includes("oppgaveregisteret"));
  const m = { ...sectionReport.matterOf({ section: body.data, asOf: body.build.law_data_as_of, registerAsOf: at && at.as_of, incoming: incoming.data, forms: of(forms), acts: of(acts), documentCarriesOut: acts && acts.page ? acts.page.document_carries_out : 0, services: rests ? sectionReport.servicesOf(rests.services, of(services)) : null, cost: rests ? consequence.costOf(rests) : null, areas: of(areas), read: ssbDays(areas && areas.provenance), spread: Object.fromEntries(lines.map(([, line], i) => [line, rows[i] || []])), circulars: of(circulars), duties: of(duties), prep: of(prep), comments: of(comments), rulings: of(rulings), bills: of(bills), later: of(later),
    instruction: instruction ? instruction.data.lovdata_url || instruction.data.document.eli : null }), code: "", areas: [], figures: null, duties: null, lawSource: {} };
  return { m, body, written: of(written), bodies: [body, incoming, forms, acts, rests && rests.body, services, areas, circularsOf(circulars), duties, prep, comments, rulings, bills, written, later && later.data ? later : null].filter(Boolean) };
}
// One layer: how many, and then everything it holds when it is opened. What AI has read stands in AI's frame, one for each model and day. `take` is the box that takes it into the text or out of it.
function sectionLayer(l, statement, take) {
  const item = r => el("li", {}, r.url ? outside(r.url, r.text) : link(r.hash, r.text), r.sub ? el("div", { class: "soft" }, r.sub) : null), facts = rows => el("ul", { class: "wb-facts" }, rows.map(f => statement(f)));
  const list = l.rows.length ? el("ul", { class: "list" }, l.rows.map(item)) : null, byAi = l.says.filter(x => x.by), plain = l.says.filter(x => !x.by), shown = l.names && l.short.length ? [...l.short, ...plain.slice(1)] : plain;   // where the list under it has the names, the sentence need not
  return el("div", { class: "wb-layer" }, el("details", {}, el("summary", {}, el("strong", {}, l.lead || (l.n === null ? "Ukjent" : number(l.n))), " ", l.n === null ? "antall " + l.title : l.n === 1 && !l.lead ? l.one : l.title, byAi.length ? [" ", notReviewed()] : null),
    l.n ? [shown.length ? facts(shown) : null, byAi.map((x, i) => kiBlock("analysis", x.by, { about: lowerFirst(l.title) }, statement(x, "p"), i ? null : list)), byAi.length ? null : l.listed === false ? null : list, l.note ? el("p", { class: "soft" }, l.note) : null] : [el("p", {}, l.none), l.ofWhole ? [facts([l.ofWhole.says]), el("p", {}, euListOf(l.ofWhole.document))] : null]), take);
}

// What the reader recommends: one of the alternatives that are in the text, or none. Nothing is chosen beforehand. `few` is said when there is too little besides going on as today to choose between.
function sectionChoice(altsOf, legend, few) {
  const choiceBox = el("div", { class: "wb-options" }), none = el("button", { type: "button", hidden: "" }, "Fjern valget"), says = el("p", { role: "status", class: "soft" }), little = el("p", { class: "note", hidden: "" }, few);
  function draw(ui) {
    const alts = altsOf(ui.s).filter(a => a.on);
    if (ui.s.choice && !alts.some(a => a.id === ui.s.choice)) { ui.s.choice = ""; says.textContent = "Anbefalingen er fjernet fordi alternativet ikke er med lenger."; ui.draw("valg"); ui.later(); }
    little.hidden = alts.filter(a => !a.today).length > 1; none.hidden = !ui.s.choice;
    const picked = ui.s.choice;
    choiceBox.replaceChildren(...alts.map(a => { const r = el("input", { type: "radio", name: "wb-choice", value: a.id }); r.checked = a.id === picked; r.addEventListener("change", () => { ui.s.choice = a.id; none.hidden = false; says.textContent = ""; ui.changed("valg"); }); return el("label", { class: "wb-tick" }, r, el("span", {}, a.title)); }));
  }
  function box(ui, why) {
    none.addEventListener("click", () => { ui.s.choice = ""; ui.changed("valg"); draw(ui); says.textContent = "Valget er fjernet."; const r = choiceBox.querySelector("input"); if (r) r.focus(); });
    return [little, el("fieldset", { class: "wb-choice" }, el("legend", {}, legend), choiceBox, none, says, why)];
  }
  return { draw, box, clear: () => { says.textContent = ""; } };
}
// What AI says for and against one way, in AI's frame. Nothing where AI has not written it.
function sectionSides(m, title, text) {
  const side = (word, claims) => [el("h4", {}, word), el("ul", { class: "wb-claims" }, claims.map(c => el("li", {}, c.text, workbench.sourcesOf(sectionReport.claimRefs(c, m)))))];
  const what = text && text.what ? text.what.map(c => el("p", {}, c.text, workbench.sourcesOf(sectionReport.claimRefs(c, m)))) : null;
  return text ? kiBlock("proposal", text, { about: (what ? "for denne paragrafen: " : "til hva som taler for og mot: ") + lowerFirst(title) }, what, side("Taler for", text.for), side("Taler mot", text.against)) : null;
}
// One kind of alternative: what AI says for and against, then what the data holds of this section, then the reader's own reasons.
function sectionWay(ui, { m, key, title, text, ground, noGround, own }) {
  const { field, tick, ownPart, statement } = ui, get = k => () => ui.s.ways[key][k], set = k => v => { ui.s.ways[key][k] = v; };
  return el("article", { class: "wb-alt" }, el("h3", {}, title), own, sectionSides(m, title, text),
    el("h4", {}, "Om denne paragrafen"), ground.length ? el("ul", { class: "wb-facts" }, ground.map(f => statement(f))) : el("p", {}, noGround),
    el("details", {}, el("summary", {}, "Skriv hva dere mener taler for og mot"), ownPart(title, field("Hva taler for?", get("gives"), set("gives"), "alt-" + key, 2), field("Hva taler mot?", get("costs"), set("costs"), "alt-" + key, 2))),
    tick("Ta med i teksten", () => !ui.s.out.includes(key), on => { ui.s.out = on ? ui.s.out.filter(x => x !== key) : [...ui.s.out, key]; }, "alternativer", "Ta med i teksten: " + title));
}
function sectionOwnWay(ui) {
  const { field, ownPart } = ui, of = (label, k, rows) => field(label, () => ui.s.own[k], v => { ui.s.own[k] = v; }, "alt-own", rows);
  return el("article", { class: "wb-alt" }, el("h3", {}, "Vårt eget alternativ"), ownPart("eget alternativ", of("Hva vil dere gjøre?", "title"), of("Hva taler for?", "gives", 2), of("Hva taler mot?", "costs", 2)), el("p", { class: "soft" }, "Kommer med i teksten når du har skrevet hva dere vil gjøre."));
}

async function sectionBench(id) {
  const movedOn = pageWatch();
  if (!id) return sectionBenchHome();
  const [found, own] = await Promise.all([sectionMatter(id, "/change-alternatives"), api("/sections/" + enc(id) + "/change-alternatives").catch(notThere)]);
  if (movedOn()) return;
  if (!found) return sectionBenchHome("Vi fant ikke paragrafen i adressen. Den kan ha fått et nytt nummer, eller adressen er feil.");
  const m = { ...found.m, texts: sectionReport.withOwn((found.written || []).filter(kiMarked), (own ? own.data : []).filter(kiMarked)) };
  const ways = sectionReport.WAYS.map(w => w[0]), choice = sectionChoice(sectionReport.alternativesOf, "Hva anbefaler dere?", "Teksten har færre enn to alternativer til ingen endring. De som skal avgjøre saken, bør ha noe å velge mellom."), drawChoice = choice.draw;
  const affected = consequence.block({ sections: [id], name: "paragrafen" }, {});   // made once: the workbench draws its parts again as the reader writes
  const parts = ui => {
    const { field, tick, ownPart, statement } = ui, facts = list => el("ul", { class: "wb-facts" }, list.map(f => statement(f))), own = (label, key, where, size = 2) => field(label, () => ui.s[key], v => { ui.s[key] = v; }, where, size);
    const layer = l => sectionLayer(l, statement, tick("Ta med", () => !ui.s.skip.includes(l.id), on => { ui.s.skip = on ? ui.s.skip.filter(x => x !== l.id) : [...ui.s.skip, l.id]; }, "l-" + l.id, "Ta med i teksten: " + l.title));
    const way = ([key, title]) => sectionWay(ui, { m, key, title, text: sectionReport.textFor(m, key), ground: m.ground[key], noGround: sectionReport.NO_GROUND[key],
      own: key === "change" ? ownPart("hva endringen går ut på", own("Hva går endringen ut på?", "change", "alt-change"), el("p", { class: "soft" }, "Skriv med egne ord. Du trenger ikke skrive lovtekst.")) : null });
    const pick = ids => ids.map(x => layer(m.layers.find(l => l.id === x)));
    return [
      [facts([...m.facts, ...m.ground.change, ...m.ground.same]), m.text ? el("details", {}, el("summary", {}, "Les paragrafen"), el("p", { style: "white-space:pre-line" }, m.text)) : null, m.next ? el("p", { class: "note" }, "Se om den nye loven løser problemet, før dere foreslår en endring i dagens lov.") : null, ownPart("problem og mål", own("Hva er problemet?", "problem", "problem"), own("Hva skal endringen føre til?", "goal", "problem"))],
      [el("p", {}, "Dette er koblet til paragrafen i dag. Det viser hvem og hva dere må se på, ikke hva en endring vil føre til."), affected, el("h3", {}, "Alt som er koblet til paragrafen"), sectionReport.twoSums(m), pick(["forskrifter", "henvisninger", "skjemaer", "tjenester", "kostnad", "krav", "veiledning", "plikter", "eos", "lovforslag", "forarbeider", "dommer"]),
        ownPart("det dataene ikke har", own("Hvor varige er virkningene, og hvem andre blir berørt?", "effects", "virkninger"), own("Hvilke prinsipielle spørsmål reiser tiltakene?", "principle", "prinsipp"))],
      [el("p", { class: "note" }, m.texts.length ? sectionReport.saidOf(m) + " Under «Om denne paragrafen» står det vi har om nettopp denne." : "KI har ikke skrevet hva som taler for og mot. Det må dere skrive."), el("p", {}, "Alle er med i teksten til du tar dem ut. Rekkefølgen er ikke en rangering."), sectionReport.WAYS.map(way),
        sectionOwnWay(ui),
        choice.box(ui, own("Hvorfor?", "why", "valg", 3)), ownPart("forutsetninger", own("Hva må være på plass for at tiltaket skal virke?", "conditions", "forutsetninger"))]];
  };
  return workbench.bench({ key: "paragraf." + id, m, areas: [], first: sectionReport.empty, parts, textOf: sectionReport.textOf, missingOf: sectionReport.missingOf, into: "høringsnotatet eller saksbehandlingssystemet", pick: "",
    nameOf: () => m.title, tidy: s => { s.out = s.out.filter(x => ways.includes(x)); s.skip = s.skip.filter(x => m.layers.some(l => l.id === x)); if (s.choice && !sectionReport.alternativesOf(s).some(a => a.id === s.choice && a.on)) s.choice = ""; },
    redraw: (ui, where) => { if (["alt-own", "alternativer"].includes(where)) drawChoice(ui); }, filled: ui => { choice.clear(); drawChoice(ui); }, visited: "Utredning: " + short(m.name, 24), bodies: [...found.bodies, own].filter(Boolean),
    heads: () => [el("p", {}, link("arbeidsbenk/paragraf", "Velg en annen paragraf"), " · ", link("section/" + enc(id), "Paragrafen i Forvaltningstvilling Norge"), " · ", link("lab/" + enc(id), "Lovlaben")), el("p", { class: "overline" }, "Arbeidsbenk · Regelutvikling"), el("h1", { class: "small" }, "Hvem blir berørt, og hva kan dere gjøre i stedet?"), el("p", { class: "lead" }, m.name + (m.own ? ": " + m.own : ""))] });
}
