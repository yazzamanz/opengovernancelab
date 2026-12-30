// ---- the workbench for a form's owner (issue #163): from one form to a message that corrects its legal basis ------------------------
// #arbeidsbenk/skjema lists the forms of one agency, #arbeidsbenk/skjema/etat-<number> is the way straight to an agency, and
// #arbeidsbenk/skjema/<form> is one form. A basis that is not in the data is told as that and never as repealed: where an act
// says in its own words that it repeals it, those words are shown with the act (issue #1014). A form is never said to be without a basis.
// The ways to solve it are the same for every form; AI has written nothing here, so what speaks for and
// against each is the reader's to write.
const formMessage = (() => {
  const FACT = "Fakta", FOUND = "Funnet av et program", SUM = "Regnestykke fra Forvaltningstvilling Norge", OWN = "Vår tekst", NAMED = 5;
  const WAYS = [["same", "Fortsette som i dag"], ["correct", "Rette hjemmelen i registeret"], ["share", "Spørre én gang, sammen med en annen etat"], ["simplify", "Forenkle skjemaet"], ["end", "Avvikle skjemaet"]];
  const NOT_REPEALED = "At en hjemmel ikke finnes i dataene, betyr ikke at den er opphevet, eller at skjemaet er uten hjemmel.", STILL_A_BASIS = "At en hjemmel oppheves, betyr ikke at skjemaet er uten hjemmel. En nyere lov eller forskrift kan gi hjemmelen i dag.";
  const filled = text => text.trim() !== "";
  const written = l => [l.title_as_written ? "«" + l.title_as_written + "»" : "", l.reference_as_written ? "«" + l.reference_as_written + "»" : ""].filter(Boolean).join(", ") || "en hjemmel uten navn";
  // The document the register's reference leads to, as it is cited. A basis is looked up by this and never by its name: an act of today often
  // has the name of the one it took the place of.
  const actOf = l => statedAct(l).words;
  const nameOf = l => (l.title_as_written || l.reference_as_written || "").trim().toLowerCase();
  const once = (rows, key) => rows.filter((r, i) => rows.findIndex(x => key(x) === key(r)) === i);
  const register = (title, url, asOf) => ({ publisher: "Brønnøysundregistrene", title, url, date: asOf ? "Slik registeret sto " + day(asOf) : "Vi vet ikke hvilken dag registeret ble lest" });
  // The form, every basis it states, what the data holds of each, and the other forms that state the same one. `changed` is the sections the
  // last change of their law names.
  function matterOf(form, links, changed, asOf) {
    const own = links.filter(l => l.form_id === form.id), title = form.title + (form.number ? " (" + form.number + ")" : "");
    const of = register("Oppgaveregisteret: " + title, form.register_page || (form.source_uri || "").replace("/oppgaveregisteret/api/skjema/", "/oppgaveregisteret/oppslag/skjema/") || "https://data.brreg.no/oppgaveregisteret/oppslag/", asOf.register), whole = register("Oppgaveregisteret, alle skjemaene", "https://data.brreg.no/oppgaveregisteret/oppslag/", asOf.register);
    const law = { publisher: "Lovdata", title: "Gjeldende lover og sentrale forskrifter, åpne data", url: "https://api.lovdata.no/", date: asOf.laws ? "Lovene slik de sto " + day(asOf.laws) + (asOf.regulations ? ", forskriftene slik de sto " + day(asOf.regulations) : "") : "Vi vet ikke hvilken dag filene ble hentet" };
    const units = form.units_stated ? { label: FACT, text: "Registeret oppgir at skjemaet gjelder " + number(form.units_stated) + (form.units_stated === 1 ? " enhet." : " enheter."), refs: [of] } : null;
    // The time the form takes. What one submission takes and how many there are is the body's own estimate; the hours of a year are worked out from them.
    const each = form.minutes_electronic || form.minutes_paper, timed = form.hours_per_year !== null && form.hours_per_year !== undefined && each;
    const time = !timed ? [] : [{ label: FACT, text: "Etaten anslår i registeret at én innsending tar " + minutesWords(each) + (form.minutes_electronic && form.minutes_paper ? " elektronisk og " + minutesWords(form.minutes_paper) + " på papir" : form.minutes_electronic ? "" : " på papir")
        + ", og at det er " + number(form.submissions_per_year) + (form.submissions_per_year === 1 ? " innsending" : " innsendinger") + " i året.", refs: [of] },
      { label: SUM, text: "Det blir " + (form.hours_per_year >= 1 ? "omtrent " : "") + (form.hours_per_year ? hoursWords(form.hours_per_year) : "under 1 time") + " i året for alle som sender inn, til sammen. Det bygger på anslagene, ikke på målinger.", refs: [of] }];
    const facts = [{ label: FACT, text: "Skjemaet «" + form.title + "»" + (form.number ? ", nummer " + form.number + "," : "") + " står i Oppgaveregisteret med " + form.owner_name + " som eier.", refs: [of] },
      form.purpose ? { label: FACT, text: "Formålet, med registerets egne ord: «" + form.purpose.trim() + "»", refs: [of] } : null,
      units, ...time].filter(Boolean);
    const stated = once(own, written).map(l => ({ label: FACT, text: "Registeret oppgir denne hjemmelen: " + written(l) + ".", refs: [of] }));
    const outside = once(own.filter(l => !l.to_id && statedAct(l).sure), l => l.to_document_id), bare = once(own.filter(l => !l.to_id && l.to_document_id && !statedAct(l).sure), l => l.to_document_id), unread = once(own.filter(l => !l.to_id && !l.to_document_id), nameOf), missing = [...outside, ...bare, ...unread], placed = once(own.filter(l => l.to_id), l => l.to_id);
    const placeName = l => l.to_kind === "section" && l.section_number ? sectionHead(l.section_number) + " i " + docName(l.to_document_title, l.to_document_short_title) : docName(l.to_document_title, l.to_document_short_title);
    const titled = l => l.title_as_written ? "«" + l.title_as_written + "»" : written(l);
    const told = outside.filter(l => l.repeal), untold = outside.filter(l => !l.repeal);
    // A basis whose title and code name two acts (issue #1013): the link follows the code, and the data does not say which of the two is wrong.
    // A misspelt title is caught too, so no error is claimed. Such a basis is never said to be in the data.
    const clashed = once(own.filter(l => l.to_id && l.title_names_another_document), l => l.to_id + "\t" + nameOf(l)), clashes = l => clashed.filter(c => c.to_id === l.to_id);
    const clashSaid = l => "Registeret skriver " + titled(l) + ", men koden viser til " + placeName(l) + ".", EITHER = "Ett av dem kan være feil.";
    const repealed = l => { const said = repealSaid(l); return { label: FOUND, text: "Om " + actOf(l) + ": " + said.text + " Ikke validert.", refs: [{ publisher: "Lovdata", title: said.title, url: said.url, date: said.day || law.date }] }; };
    const found = [...outside.flatMap(l => [{ label: FOUND, text: "Registeret viser til " + actOf(l) + " for " + titled(l) + ". Den finnes ikke i dataene, som har gjeldende lover og sentrale forskrifter.", refs: [of, law] }, ...(l.repeal ? [repealed(l)] : [])]),
      ...bare.map(l => ({ label: FOUND, text: "Lenken i registeret viser til " + actOf(l) + " for " + titled(l) + ". Vi vet derfor ikke om hjemmelen finnes i dataene.", refs: [of] })),
      ...unread.map(l => ({ label: FOUND, text: "Vi klarte ikke å lese hvilken lov eller forskrift registeret viser til for " + titled(l) + ".", refs: [of] })),
      ...placed.flatMap(l => clashes(l).length ? clashes(l).map(c => ({ label: FOUND, text: clashSaid(c) + " " + EITHER, refs: [of, law] })) : [{ label: FOUND, text: "Oppgitt hjemmel finnes i dataene: " + placeName(l) + ".", refs: [of, law] }])];
    const news = placed.flatMap(l => changed.filter(c => c.section_id === l.to_id).map(c => ({ label: FOUND, text: "Den siste endringen av " + (c.kind === "law" ? "loven" : "forskriften") + (c.applies_from ? (notBegun(c.applies_from) ? ", som trer i kraft " : ", i kraft ") + day(c.applies_from) + "," : (c.other_days || []).length ? ", en del i kraft, dag ikke kjent," : "") + " nevner " + placeName(l) + ". Vi vet ikke om endringen betyr noe for skjemaet.", refs: [law] })));
    // The matter in one sentence, for the first step; the analysis has each basis for itself.
    const all = missing.length + placed.length, listed = (rows, name) => rows.map(name).join(", ");
    const gone = !outside.length ? "" : (all === 1 ? "Den finnes ikke i dataene: " : number(outside.length) + " av dem finnes ikke i dataene: ") + listed(outside, l => actOf(l) + " (" + titled(l) + ")") + "."
      + (!told.length ? "" : outside.length === 1 ? " En nyere " + (repealSaid(told[0]).law ? "lov" : "forskrift") + " sier at den oppheves (ikke validert)." : " Nyere lover eller forskrifter sier at " + (untold.length ? number(told.length) + " av disse" : "alle disse") + " oppheves (ikke validert).");
    // What a missing basis does not mean. It is said of those no act was found to repeal; for the others, only that the form may still have a basis.
    const means = [!untold.length ? "" : (told.length ? "Vi fant ingen lov eller forskrift som opphever " + listed(untold, actOf) + ". " : "") + NOT_REPEALED, told.length ? STILL_A_BASIS : ""].filter(Boolean).join(" ");
    const loose = !bare.length ? "" : (all === 1 ? "Vi vet ikke om den finnes i dataene, fordi lenken i registeret mangler nummer: " : "Vi vet ikke om " + number(bare.length) + " av dem finnes i dataene, fordi lenken i registeret mangler nummer: ") + listed(bare, titled) + ".";
    const dim = !unread.length ? "" : (all === 1 ? "Vi klarte ikke å lese hva registeret viser til: " : number(unread.length) + " av dem klarte vi ikke å lese: ") + listed(unread, titled) + ".";
    // In the summary, one sentence for each title and act: «… viser til § 6 og § 23 i Personopplysningsloven».
    const pairs = once(clashed, l => nameOf(l) + "\t" + l.to_document_id).map(l => clashed.filter(c => nameOf(c) === nameOf(l) && c.to_document_id === l.to_document_id));
    const pairSaid = group => group.every(c => c.to_kind === "section" && c.section_number) && group.length > 1
      ? "Registeret skriver " + titled(group[0]) + ", men koden viser til " + group.map(c => sectionHead(c.section_number)).join(" og ") + " i " + docName(group[0].to_document_title, group[0].to_document_short_title) + "." : group.map(clashSaid).join(" ");
    const sound = placed.filter(l => !clashes(l).length).length, odd = !pairs.length ? "" : pairs.map(pairSaid).join(" ") + " " + (pairs.length === 1 ? EITHER : "I hvert av parene kan det ene være feil.");
    const there = missing.length ? [gone, loose, dim] : !clashed.length ? [(all === 1 ? "Den finnes" : "Alle finnes") + " i dataene."] : [sound ? number(sound) + " av dem finnes i dataene." : ""];
    const short = { label: FOUND, text: "Skjemaet oppgir " + number(all) + (all === 1 ? " hjemmel. " : " ulike hjemler. ") + [...there, odd].filter(Boolean).join(" "), refs: [of, law] };
    // Other forms with the same basis: on the same section or document, also one the data does not have. A form that states a whole act shares it with those that state a section of it (issue #1015). One whose link has no number, or could not be read, is held by its name.
    const shared = [...outside.map(l => [l, x => x.to_document_id === l.to_document_id, actOf(l)]), ...[...bare, ...unread].filter(nameOf).map(l => [l, x => nameOf(x) === nameOf(l), titled(l)]), ...placed.map(l => l.to_kind === "section" ? [l, x => x.to_id === l.to_id, placeName(l)] : [l, x => x.to_id && x.to_document_id === l.to_document_id, placeName(l) + " eller en paragraf i " + (l.to_kind === "law" ? "loven" : "forskriften")])].map(([l, same, name]) => {
      const rows = once(links.filter(x => x.form_id !== form.id && same(x)), x => x.form_id), away = rows.filter(x => x.owner_name !== form.owner_name);
      if (!rows.length) return null;
      const names = away.slice(0, NAMED).map(x => "«" + x.form_title + "» (" + x.owner_name + ")").join(", ");
      return { away: away.length, label: FOUND, text: number(rows.length) + (rows.length === 1 ? " annet skjema oppgir " : " andre skjemaer oppgir ") + name + ". " + (rows.length === 1 ? (away.length ? "Det har en annen eier: " + names : "Det har samme eier") + "." : away.length ? number(away.length) + " av dem har en annen eier: " + names + (away.length > NAMED ? " og " + number(away.length - NAMED) + " til" : "") + "." : "Ingen av dem har en annen eier."), refs: [whole] };
    }).filter(Boolean);
    return { form, title, short, facts, units, time, stated, found, news, shared, means, untold: untold.length, missing: missing.length, outside: outside.length, clashed: clashed.length };
  }
  const empty = () => ({ v: 1, when: "", out: [], laws: [], basis: "", ways: Object.fromEntries(WAYS.map(([id]) => [id, { gives: "", costs: "" }])), own: { title: "", gives: "", costs: "" }, choice: "", why: "" });
  const picked = s => s.laws.map(l => l.split("\t")).filter(p => p.length === 2 && /^(law|forskrift):/.test(p[0])).map(([id, title]) => ({ id, title }));   // "id, tab, name", since a draft holds only strings
  const alternativesOf = s => [...WAYS.map(([id, title]) => ({ id, title, own: s.ways[id], on: !s.out.includes(id) })), { id: "own", title: s.own.title.trim(), own: s.own, on: !!s.own.title.trim() }];
  const lawPage = id => "https://lovdata.no/" + (id.startsWith("law:") ? "lov/" : "forskrift/") + id.split(":")[1];
  function missingOf(m, s) {
    const correct = alternativesOf(s).find(a => a.id === "correct");
    return [s.choice ? null : "Forslaget er ikke fylt ut.", correct.on && !picked(s).length && !s.basis.trim() ? "Riktig hjemmel er ikke fylt ut." : null, s.when.trim() ? null : "Frist er ikke fylt ut."].filter(Boolean);
  }
  // What the data says of one way, beside the reader's own words. Null where it says nothing.
  function groundOf(m, id) {
    if (id === "share") return m.shared.filter(x => x.away);
    if (id === "simplify") return m.time.length ? [...(m.units ? [m.units] : []), ...m.time] : [];
    return [];
  }
  const NO_GROUND = { share: "Vi fant ingen skjemaer fra andre etater med samme oppgitte hjemmel.", simplify: "Vi har ikke tall for hvor lang tid skjemaet tar.", end: "Vi vet ikke hvem som bruker opplysningene i dag.", same: "Registeret oppgir da fortsatt hjemmelen slik den står." };
  function textOf(m, s, today) {
    const w = workbench.writer({ ...m, name: m.form.owner_name }), { blocks, head, sub, p, say, mine, made, list } = w;
    blocks.push({ kind: "kind", text: "ENDRINGSMELDING FOR ET SKJEMA (UTKAST)" }, { kind: "title", text: m.title, at: "saken" });
    made(today);
    head("SKJEMAET", "saken"); for (const f of m.facts) say(f, "saken");
    if (s.when.trim()) mine(", frist", s.when, "saken"); else p("Frist: ikke fylt ut.", "saken");
    head("OPPGITT HJEMMEL", "hjemmel"); for (const f of m.stated) say(f, "hjemmel");
    head("DETTE FANT VI", "funn"); for (const f of [...m.found, ...m.news]) say(f, "funn");
    if (m.outside) p(m.means + (m.untold ? " Det kan være en lokal forskrift, en lov eller forskrift som er avløst av en ny, eller et feil nummer i registeret." : "") + " En gjeldende lov eller forskrift kan ha samme navn.", "funn");
    head("ANDRE SKJEMAER MED SAMME HJEMMEL", "andre");
    if (m.shared.length) for (const f of m.shared) say(f, "andre"); else p("Vi fant ingen andre skjemaer med samme oppgitte hjemmel.", "andre");
    head("ALTERNATIVER", "alternativer"); p("Rekkefølgen er ikke en rangering.", "alternativer");
    const alts = alternativesOf(s);
    for (const a of alts.filter(x => x.on)) {
      const at = "alt-" + a.id; sub(a.id === "own" ? "Vårt eget alternativ: " + a.title : a.title, at);
      if (a.id === "correct") {
        for (const l of picked(s)) blocks.push({ kind: "p", label: OWN + ", riktig hjemmel", text: l.title + ", " + lawPage(l.id) + " .", at });
        if (s.basis.trim()) mine(", riktig hjemmel", s.basis, at); else if (!picked(s).length) mine(", riktig hjemmel", "", at);
      } else if (NO_GROUND[a.id]) p(!groundOf(m, a.id).length ? NO_GROUND[a.id] : a.id === "share" ? "Skjemaene fra andre etater står over." : "Anslagene for tid står under «Skjemaet».", at);
      if (filled(a.own.gives)) mine(", for", a.own.gives, at);
      if (filled(a.own.costs)) mine(", mot", a.own.costs, at);
      if (!filled(a.own.gives) && !filled(a.own.costs)) p("Hva som taler for og mot, er ikke fylt ut.", at);
    }
    head("FORSLAG", "valg");
    const chosen = alts.find(a => a.id === s.choice && a.on);
    if (chosen) { blocks.push({ kind: "p", label: OWN, text: "Vi foreslår «" + chosen.title + "».", at: "valg" }); mine(", begrunnelse", s.why, "valg"); }
    else { p("Forslaget er ikke fylt ut. Den som sender meldingen, må skrive det.", "valg"); if (s.why.trim()) mine(", begrunnelse", s.why, "valg"); }
    head("DETTE KAN BARE EIEREN AV SKJEMAET BEKREFTE");
    p("Hvilken hjemmel som gjelder for skjemaet i dag."); p("Hvem som bruker opplysningene, og til hva."); p(m.time.length ? "Om anslagene for tid i registeret stemmer i dag." : "Hvor lang tid det tar å fylle ut skjemaet. Det har vi ikke tall for.");
    head("USIKKERHET");
    p("Hjemlene er sammenlignet med lovdataene av et program. Ingen fagperson har kontrollert resultatet.");
    p("Opplysninger kan mangle eller være endret. Kontroller kildene før meldingen sendes.");
    return list();
  }
  return { WAYS, NO_GROUND, FOUND, matterOf, empty, picked, alternativesOf, missingOf, groundOf, textOf };
})();

const agencyKey = "arbeidsbenk-etat";
// The forms of one agency that state a basis we did not find in the data, by name. It says how many forms the agency has in all, and never that one is without a basis.
async function formOwnerList(orgnr) {
  const movedOn = pageWatch();
  const [body, links] = await Promise.all([everyRow("/forms"), everyRow("/form-links")]), rows = formRows(body.data, links.data);
  if (movedOn()) return;
  const agencies = [...new Map(rows.map(r => [r.owner_organisation_number, r.owner_name])).entries()].filter(([n]) => n).sort((a, b) => a[1].localeCompare(b[1], "nb"));
  const chosen = agencies.find(([n]) => n === (orgnr || keep.get(agencyKey))) || null, pick = el("select", { id: "wb-etat" }, el("option", { value: "" }, "Velg etat"), agencies.map(([n, name]) => el("option", { value: n, selected: chosen && chosen[0] === n ? "" : null }, name)));
  pick.addEventListener("change", () => { keep.set(agencyKey, pick.value); location.hash = "#arbeidsbenk/skjema" + (pick.value ? "/etat-" + pick.value : ""); });
  const own = chosen ? rows.filter(r => r.owner_organisation_number === chosen[0]).sort((a, b) => a.title.localeCompare(b.title, "nb")) : [], lacks = own.filter(toLookAt), rest = own.filter(r => !toLookAt(r));
  const item = r => el("li", {}, link("arbeidsbenk/skjema/" + enc(r.id), r.title), r.number ? el("span", { class: "soft" }, " " + r.number) : null, r.missing ? el("div", { class: "soft" }, "Oppgitt hjemmel finnes ikke i dataene: " + r.missing) : null, r.unsure ? el("div", { class: "soft" }, "Vi vet ikke om oppgitt hjemmel finnes i dataene: " + r.unsure) : null,
    r.clash ? el("div", { class: "soft" }, r.clash + ". Ett av dem kan være feil.") : null);
  visit("Arbeidsbenk: skjemaer");
  show(el("p", {}, link("forms", "Alle skjemaer")), el("p", { class: "overline" }, "Arbeidsbenk · Skjemaforvaltning"), el("h1", { class: "small" }, "Hvilket skjema skal dere se på?"),
    el("p", { class: "lead" }, "Velg etat og skjema. Du får det registeret oppgir, det vi fant i lovdataene, og en melding du kan lime inn i saksbehandlingssystemet eller sende til Oppgaveregisteret."),
    el("p", { class: "wb-p" }, el("label", { for: "wb-etat" }, "Hvilken etat gjelder det?"), pick),
    orgnr && !chosen ? el("p", { class: "note" }, "Etaten i adressen har ingen skjemaer i dataene.") : null,
    chosen ? [el("section", { class: "group" }, el("h2", { class: "small" }, "Skjemaer å se på"),
      el("p", {}, number(lacks.length) + " av " + number(own.length) + (own.length === 1 ? " skjema" : " skjemaer") + " fra " + chosen[1] + " oppgir minst én hjemmel vi ikke fant, eller en hjemmel der navnet og koden viser til ulike lover eller forskrifter. Det betyr ikke at hjemmelen er opphevet, eller at skjemaet er uten hjemmel."),
      lacks.length ? el("ul", { class: "list" }, lacks.map(item)) : null),
      rest.length ? el("details", { class: "more" }, el("summary", {}, "Skjemaer der alle oppgitte hjemler finnes i dataene (" + number(rest.length) + ")"), el("ul", { class: "list" }, rest.map(item))) : null] : null, caveats(links));
  foot(body, links);
}

async function formBench(id) {
  const movedOn = pageWatch();
  if (!id) return formOwnerList("");
  if (id.startsWith("etat-")) return formOwnerList(id.slice(5));
  const [body, links, changes] = await Promise.all([everyRow("/forms"), everyRow("/form-links"), everyRow("/changed-sections", { on: "forms" }).catch(notThere)]), form = body.data.find(f => f.id === id);
  if (movedOn()) return;
  if (!form) { visit("Arbeidsbenk"); show(el("h1", { class: "small" }, "Fant ikke skjemaet"), el("p", {}, "Skjemaet er ikke lenger i registeret slik vi leste det, eller adressen er feil. ", link("arbeidsbenk/skjema", "Velg et skjema"))); foot(body); return; }
  const at = body.provenance.find(p => String(p.source).includes("oppgaveregisteret")), law = body.build.law_data_as_of || {}, cut = d => d ? d.slice(0, 10) : null;
  const m = { ...formMessage.matterOf(form, links.data, changes ? changes.data : [], { register: cut(at && at.as_of), laws: cut(law.laws), regulations: cut(law.regulations) }), code: "", areas: [], figures: null, duties: null, lawSource: {} };
  const known = [...formMessage.WAYS.map(w => w[0])], choiceBox = el("div", { class: "wb-options" }), none = el("button", { type: "button", hidden: "" }, "Fjern valget"), says = el("p", { role: "status", class: "soft" }), few = el("p", { class: "note", hidden: "" }, "Meldingen har bare ett alternativ. De som skal avgjøre saken, bør ha noe å velge mellom.");
  function drawChoice(ui) {
    const alts = formMessage.alternativesOf(ui.s).filter(a => a.on);
    if (ui.s.choice && !alts.some(a => a.id === ui.s.choice)) { ui.s.choice = ""; says.textContent = "Forslaget er fjernet fordi alternativet ikke er med lenger."; ui.draw("valg"); ui.later(); }
    few.hidden = alts.length > 1; none.hidden = !ui.s.choice;
    choiceBox.replaceChildren(...alts.map(a => { const r = el("input", { type: "radio", name: "wb-choice", value: a.id }); r.checked = a.id === ui.s.choice; r.addEventListener("change", () => { ui.s.choice = a.id; none.hidden = false; says.textContent = ""; ui.changed("valg"); }); return el("label", { class: "wb-tick" }, r, el("span", {}, a.title)); }));
  }
  let drawLaws = () => {};
  const parts = ui => {
    const { field, tick, ownPart, statement } = ui, facts = rows => el("ul", { class: "wb-facts" }, rows.map(f => statement(f)));
    // The law or regulation that should stand there instead: found by its name in the data, and chosen by the reader.
    const input = el("input", { type: "search", id: "wb-lov", class: "wb-field", autocomplete: "off" }), hits = el("div", {}), count = el("p", { role: "status", class: "soft" }), taken = el("div", {}); let turn = 0, timer = null;
    const lawRow = (id, title, on) => { const node = el("input", { type: "checkbox" }); node.checked = on; node.addEventListener("change", () => { ui.s.laws = node.checked ? [...ui.s.laws, id + "\t" + title] : ui.s.laws.filter(l => !l.startsWith(id + "\t")); drawLaws(); ui.changed("alt-correct"); input.focus({ preventScroll: true }); });
      return el("div", { class: "wb-duty" }, el("label", { class: "wb-tick" }, node, el("span", {}, title)), el("div", { class: "soft wb-duty-links" }, link("document/" + enc(id), "Se den her"))); };
    let last = [];
    drawLaws = () => { const has = formMessage.picked(ui.s); taken.replaceChildren(...has.map(l => lawRow(l.id, l.title, true))); hits.replaceChildren(...last.filter(r => !has.some(l => l.id === r.id)).map(r => lawRow(r.id, docName(r.title, r.short_title), false))); };
    const look = async () => { const mine = ++turn, q = input.value.trim(); if (q.length < 3) { last = []; count.textContent = ""; drawLaws(); return; }
      let got; try { got = await api("/search", { in: "document", q: q + "*", limit: 8 }); } catch (error) { if (mine === turn) { last = []; drawLaws(); count.textContent = error && error.failed ? "Vi fikk ikke søkt. Prøv igjen." : "Skriv minst ett ord."; } return; }
      if (mine !== turn) return; last = got.data; drawLaws(); count.textContent = last.length ? number(last.length) + (last.length === 8 ? " treff vises. Skriv flere ord for å snevre inn." : " treff.") : "Ingen treff. Prøv et annet ord fra navnet."; };
    input.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(look, 250); });
    const correct = [el("p", { class: "wb-p" }, el("label", { for: "wb-lov" }, "Finn loven eller forskriften som er riktig i dag"), input, el("span", { class: "soft" }, "Søk i navnet, for eksempel «statistikk».")), count, taken, hits, ownPart("riktig hjemmel", field("Paragraf, eller en hjemmel som ikke finnes i søket", () => ui.s.basis, v => { ui.s.basis = v; }, "alt-correct"))];
    const way = ([id, title]) => { const ground = formMessage.groundOf(m, id), get = k => () => ui.s.ways[id][k], set = k => v => { ui.s.ways[id][k] = v; };
      return el("article", { class: "wb-alt" }, el("h3", {}, title), id === "correct" ? correct : ground.length ? facts(ground) : null, formMessage.NO_GROUND[id] && !ground.length ? el("p", {}, formMessage.NO_GROUND[id]) : null,
        el("details", {}, el("summary", {}, "Skriv hva som taler for og mot"), ownPart(title, field("Hva taler for?", get("gives"), set("gives"), "alt-" + id, 2), field("Hva taler mot?", get("costs"), set("costs"), "alt-" + id, 2))),
        tick("Ta med i teksten", () => !ui.s.out.includes(id), on => { ui.s.out = on ? ui.s.out.filter(x => x !== id) : [...ui.s.out, id]; }, "alternativer", "Ta med i teksten: " + title)); };
    none.addEventListener("click", () => { ui.s.choice = ""; ui.changed("valg"); drawChoice(ui); says.textContent = "Valget er fjernet."; const r = choiceBox.querySelector("input"); if (r) r.focus(); });
    return [
      [facts([m.short, ...m.facts]), ownPart("frist", field("Når må det avgjøres?", () => ui.s.when, v => { ui.s.when = v; }, "saken")), formPage(form)],
      [el("h3", {}, "Hjemlene registeret oppgir"), facts(m.stated), el("h3", {}, "Dette fant vi i lovdataene"), facts([...m.found, ...m.news]), m.outside ? el("p", { class: "soft" }, m.means + " En gjeldende lov eller forskrift kan ha samme navn.") : null, changes ? null : el("p", { class: "soft" }, "Vi har ikke sjekket om paragrafene er endret."),
        el("h3", {}, "Andre skjemaer med samme hjemmel"), m.shared.length ? facts(m.shared) : el("p", {}, "Vi fant ingen andre skjemaer med samme oppgitte hjemmel.")],
      [el("p", { class: "note" }, "KI har ikke skrevet forslag for dette skjemaet. Alternativene er de samme for alle skjemaer. Hva som taler for og mot, må dere skrive."), el("p", {}, "Alle er med i teksten til du tar dem ut. Rekkefølgen er ikke en rangering."), formMessage.WAYS.map(way),
        el("article", { class: "wb-alt" }, el("h3", {}, "Vårt eget alternativ"), ownPart("eget alternativ", field("Hva vil dere gjøre?", () => ui.s.own.title, v => { ui.s.own.title = v; }, "alt-own"), field("Hva taler for?", () => ui.s.own.gives, v => { ui.s.own.gives = v; }, "alt-own", 2), field("Hva taler mot?", () => ui.s.own.costs, v => { ui.s.own.costs = v; }, "alt-own", 2)), el("p", { class: "soft" }, "Kommer med i teksten når du har skrevet hva dere vil gjøre.")),
        few, el("fieldset", { class: "wb-choice" }, el("legend", {}, "Hva foreslår dere?"), choiceBox, none, says, field("Hvorfor?", () => ui.s.why, v => { ui.s.why = v; }, "valg", 3))]];
  };
  return workbench.bench({ key: "skjema." + id, m, areas: [], first: formMessage.empty, parts, textOf: formMessage.textOf, missingOf: formMessage.missingOf, into: "saksbehandlingssystemet, eller i meldingen til Oppgaveregisteret", pick: "",
    nameOf: () => m.title, tidy: s => { s.out = s.out.filter(x => known.includes(x)); if (s.choice && !formMessage.alternativesOf(s).some(a => a.id === s.choice && a.on)) s.choice = ""; },
    redraw: (ui, where) => { if (["alt-own", "alternativer"].includes(where)) drawChoice(ui); }, filled: ui => { says.textContent = ""; drawLaws(); drawChoice(ui); }, visited: "Skjema: " + short(form.title, 22), bodies: [body, links],
    heads: () => [el("p", {}, link("arbeidsbenk/skjema/etat-" + enc(form.owner_organisation_number || ""), "Alle skjemaer fra etaten"), " · ", link("form/" + enc(form.id), "Skjemaet i Forvaltningstvilling Norge")), el("p", { class: "overline" }, "Arbeidsbenk · " + form.owner_name),
      el("h1", { class: "small" }, m.missing ? "Hva skal dere gjøre med hjemmelen til skjemaet?" : "Hva skal dere gjøre med skjemaet?"), el("p", { class: "lead" }, m.title), el("p", { class: "wb-when" }, el("strong", {}, "Når: "), "Registeret oppgir ingen frist.")] });
}
