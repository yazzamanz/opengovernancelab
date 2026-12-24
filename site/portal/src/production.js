// ---- what a service costs to run, apart from what is paid out, against how much it delivers. One kommune, or the country. ----
// The figures are SSB's; what belongs to a service is the project's own list, not reviewed. A kommune stands beside the middle half of
// the kommuner of about its size. Nothing is ranked or coloured, and no figure is called good, bad or a saving.
const PRODUCTION_SIZES = { small: "under 5 000 innbyggere", medium: "5 000 til 19 999 innbyggere", large: "20 000 innbyggere eller flere" };
const PRODUCTION_KINDS = [
  ["case", "Saker, søknader og utbetalinger", "Her går mye av arbeidet med til å ta imot, vurdere og svare."],
  ["shared", "Administrasjon", "Dette er felles for alle tjenestene. Vi har ikke fordelt det på dem."],
  ["direct", "Tjenester der folk møter folk", "Her er det meste tid sammen med barn, elever, pasienter og brukere. Bare papirarbeidet rundt kan automatiseres, og hvor mye det er, finnes ikke i dataene våre."]];
const PRODUCTION_PROBLEMS = {
  no_accounts: "Kommunen har ingen tall for dette hos SSB.", no_count: "SSB oppgir ikke antallet for kommunen.", no_payout_figure: "SSB oppgir ikke hva som er utbetalt, så vi kan ikke skille ut driften.",
  payout_larger_than_spending: "SSB oppgir mer utbetalt enn kommunen har ført på tjenesten. Da kan vi ikke skille ut driften.", nothing_spent: "Kommunen har ikke ført noen drift her. En annen kommune kan gjøre arbeidet.",
  count_of_another_year: "Antallet er fra et annet år enn regnskapet." };
// Amounts are in 1000 kroner. Under a million they are written out, so that a small kommune does not read "0 mill."
const productionKroner = thousands => thousands === null || thousands === undefined ? "–" : Math.abs(thousands) < 1000 ? number(thousands * 1000) + " kr" : (thousands < 0 ? "−" : "") + kroner(Math.abs(thousands));
// Where a kommune's figure lies against the middle half of its size: "above", "below", "inside", or null when there is nothing to set it against.
function productionPlace(service, line, size) {
  const s = (service.spread || {})[size];
  if (!s || !line || line.kroner_per_unit === null || line.few_units) return null;
  return line.kroner_per_unit > s.upper ? "above" : line.kroner_per_unit < s.lower ? "below" : "inside";
}
const productionSum = (services, own, kind, field) => services.filter(s => s.kind === kind).reduce((n, s) => n + ((own ? own.get(s.id) || {} : s)[field] || 0), 0);
function productionIncludes(s) {
  return el("details", { class: "not-in-note" }, el("summary", {}, "Hva er med?"), s.note ? el("p", {}, s.note) : null, s.no_count_reason ? el("p", {}, s.no_count_reason) : null,
    el("p", { class: "soft" }, "KOSTRA-funksjon " + s.functions.join(", ") + ". SSB-tabell ", s.tables.map((t, i) => { const id = t.split(":").pop(); return [i ? ", " : "", outside("https://www.ssb.no/statbank/table/" + id, id)]; }), "."));
}
function productionTable(services, own, size, year, kind) {
  const rows = services.filter(s => s.kind === kind), pays = rows.some(s => s.payout_label);
  const heads = ["Tjeneste", pays ? "Betalt ut" : null, "Drift", "Antall", "Drift per stykk", own ? "Like store kommuner" : "Midten, små / mellomstore / store"];
  const cell = (i, num, ...inner) => heads[i] ? el("td", { class: num ? "num" : null, "data-head": heads[i] }, inner) : null;
  const between = s => { const r = (s.spread || {})[size]; return r ? [number(r.lower) + "–" + number(r.upper) + " kr"] : "–"; };
  const middles = s => Object.keys(PRODUCTION_SIZES).some(k => (s.spread || {})[k]) ? Object.keys(PRODUCTION_SIZES).map(k => s.spread[k] ? number(s.spread[k].median) : "–").join(" / ") + " kr" : "–";
  return el("div", { class: "datatable" }, el("table", { class: "rows plain" },
    el("caption", {}, "Regnskap " + year + " fra SSB. " + (own ? "Den siste kolonnen viser hvor den midterste halvdelen av kommunene med " + PRODUCTION_SIZES[size] + " ligger."
      : "Alle kommuner med tall lagt sammen. Den siste kolonnen viser kommunen i midten, for hver størrelse.")),
    el("thead", {}, el("tr", {}, heads.map((h, i) => h ? el("th", { scope: "col", class: i ? "num" : null }, h) : null))),
    el("tbody", {}, rows.map(s => { const l = own ? own.get(s.id) : s, few = own && l.few_units && l.kroner_per_unit !== null;
      const why = own && l.problem ? PRODUCTION_PROBLEMS[l.problem] : null;
      return el("tr", {}, el("th", { scope: "row" }, s.label, why ? el("div", { class: "soft" }, why) : null, productionIncludes(s)),
        cell(1, true, s.payout_label ? productionKroner(l.payouts) : "–"), cell(2, true, productionKroner(l.operations)),
        cell(3, true, s.count_label ? (l.count === null ? "–" : [number(l.count), el("div", { class: "soft" }, s.count_label), own || s.kommuner_with_count === s.kommuner ? null : el("div", { class: "soft" }, "i " + number(s.kommuner_with_count) + " kommuner")]) : "–"),
        cell(4, true, l.kroner_per_unit === null ? "–" : [number(l.kroner_per_unit) + " kr", el("div", { class: "soft" }, "per " + s.count_unit), few ? el("div", { class: "soft" }, "få, så tallet er usikkert") : null]),
        cell(5, true, own ? between(s) : middles(s))); }))));
}
// What stands apart from the kommuner of the same size, the largest running cost first. Facts only: above or below the middle half.
function productionApart(services, own, size, name) {
  const found = services.map(s => ({ s, l: own.get(s.id), at: productionPlace(s, own.get(s.id), size) })).filter(r => r.at === "above" || r.at === "below").sort((a, b) => b.l.operations - a.l.operations);
  const compared = services.filter(s => productionPlace(s, own.get(s.id), size)).length;
  const item = ({ s, l }) => el("li", {}, el("strong", {}, s.label + ": "), number(l.kroner_per_unit) + " kr per " + s.count_unit + ". Den midterste halvdelen ligger mellom " + number(s.spread[size].lower) + " og " + number(s.spread[size].upper) + " kr. Driften er " + productionKroner(l.operations) + " i alt.");
  const part = (at, words) => { const rows = found.filter(r => r.at === at); return rows.length ? [el("h3", { class: "small" }, words), el("ul", { class: "list" }, rows.map(item))] : null; };
  return el("section", { class: "group", id: "p-skiller" }, el("h2", { class: "small" }, "Her skiller " + name + " seg ut"),
    compared ? el("p", {}, "Vi har sammenlignet " + number(compared) + " tjenester med kommuner med " + PRODUCTION_SIZES[size] + ". " + (found.length ? "Av dem ligger " + number(found.length) + " utenfor den midterste halvdelen. Den største driften står først." : "Alle ligger innenfor den midterste halvdelen."))
      : el("p", {}, "Kommunen har for få saker og brukere til at en sammenligning sier noe."),
    part("above", "Høyere drift per stykk enn de fleste"), part("below", "Lavere drift per stykk enn de fleste"),
    found.length ? el("p", { class: "soft" }, "Tallene sier at noe er annerledes, ikke hvorfor. Det kan være hva brukerne trenger, hvordan kommunen fører regnskapet, eller hvordan arbeidet er lagt opp.") : null);
}
// The reader's own assumption: how much of the working time goes away. The page works out what that time costs and how many more units
// the same time would cover, and says what is left out.
function productionTry(services, own) {
  const choices = services.filter(s => s.kind !== "direct").map(s => ({ s, l: own.get(s.id) })).filter(r => r.l && r.l.wages > 0 && r.l.operations > 0);
  if (!choices.length) return null;
  const pick = el("select", { id: "p-tjeneste" }, choices.map(({ s }, i) => el("option", { value: String(i) }, s.label)));
  const share = el("input", { type: "number", id: "p-prosent", min: "0", max: "100", step: "1", value: "10", inputmode: "numeric" }), out = el("div", { role: "status" });
  const draw = () => { const { s, l } = choices[Number(pick.value)], p = Number(share.value);
    if (share.value.trim() === "" || !(p >= 0 && p <= 100)) { out.replaceChildren(el("p", { class: "error" }, "Skriv et tall fra 0 til 100.")); return; }
    const time = l.wages * p / 100, more = s.kind === "case" && l.count && p < 100 ? Math.round(l.count * p / (100 - p)) : null;
    out.replaceChildren(el("p", {}, el("strong", {}, "Arbeidstid for " + productionKroner(Math.round(time)) + " i året"), " blir fri til annet arbeid. Lønn i alt er " + productionKroner(l.wages) + "."),
      more === null ? "" : el("p", {}, "Med samme bemanning kunne kommunen da behandlet rundt " + number(more) + " flere per år, i tillegg til dagens " + number(l.count) + " " + s.count_label + ".")); };
  pick.addEventListener("change", draw); share.addEventListener("input", draw); draw();
  return el("section", { class: "impact", "aria-labelledby": "p-prov" }, el("p", { class: "overline" }, "Din egen forutsetning"), el("h2", { class: "small", id: "p-prov" }, "Hva om arbeidet tok mindre tid?"),
    el("p", {}, "Velg en tjeneste, og skriv hvor mye av arbeidstiden du tror kan bli borte med bedre systemer eller KI."),
    el("p", {}, el("label", { for: "p-tjeneste" }, "Tjeneste: "), pick), el("p", {}, el("label", { for: "p-prosent" }, "Prosent av arbeidstiden: "), share), out,
    el("p", { class: "limits" }, "Prosenten er din egen. Dataene sier ikke hvor mye som kan automatiseres. Vi har ikke trukket fra hva det koster å lage og drifte systemet. Fri tid er ikke en innsparing: kommunen velger hva den skal brukes til."));
}
async function productionView(asked) {
  const code = asked === "alle" ? null : asked || (mineKommune() || {}).code || null;
  const [body, areas] = await Promise.all([api("/service-production"), api("/service-areas").catch(notThere)]);
  const kommuner = await kommuneNames(areas ? areas.data.filter(a => a.cost_lines.length) : []);
  const one = code && /^\d{4}$/.test(code) ? await api("/service-production/" + enc(code)).catch(notThere) : null;
  if (one && !asked) history.replaceState(null, "", "#produksjon/" + enc(code));
  const services = body.data, own = one ? new Map(one.data.lines.map(l => [l.service_id, l])) : null, name = one ? one.data.region_name : null, size = one ? one.data.size : null, year = services[0].year;
  visit(one ? "Drift: " + short(name, 20) : "Hva det koster å drive tjenestene");
  const pick = el("input", { type: "text", id: "produksjon-velg", list: "produksjon-navn", autocomplete: "off", placeholder: "Skriv navnet" }), says = el("p", { class: "soft", role: "status" });
  const picker = !kommuner.length ? null : el("form", { class: "kommunevalg" }, el("label", { for: "produksjon-velg" }, one ? "Bytt kommune" : "Velg kommune"), pick,
    el("datalist", { id: "produksjon-navn" }, kommuner.slice().sort((x, y) => x.name.localeCompare(y.name, "nb")).map(k => el("option", { value: k.name }))),
    el("button", { type: "submit" }, "Vis"), one ? link("produksjon/alle", "Alle kommuner samlet") : null, says);
  if (picker) picker.addEventListener("submit", event => { event.preventDefault(); const several = kommunerNamed(kommuner, pick.value);
    if (several.length === 1) location.hash = "produksjon/" + enc(several[0].code);
    else if (several.length && several.length < 7) says.replaceChildren("Flere kommuner passer. Velg: ", ...several.map(k => el("button", { type: "button", onclick: () => { location.hash = "produksjon/" + enc(k.code); } }, k.name)));
    else says.textContent = pick.value.trim() ? "Fant ikke én kommune med det navnet. Velg et navn fra listen." : "Skriv navnet på kommunen først."; });
  if (code && !one) {
    show(trailBar(), el("h1", { class: "small" }, "Vi har ingen tall for kommune " + code), el("p", {}, "Numrene endres når kommuner slås sammen eller deles. Velg kommunen din her."), picker, el("p", {}, link("produksjon/alle", "Se alle kommuner samlet")));
    foot(body); return;
  }
  const sum = (kind, field = "operations") => productionSum(services, own, kind, field), paid = services.reduce((n, s) => n + ((own ? own.get(s.id) : s).payouts || 0), 0);
  const tile = (label, figure, under) => el("li", { class: "stat" }, el("div", { class: "label" }, label), el("div", { class: "figure" }, figure), el("div", { class: "sub" }, under));
  const largest = services.filter(s => s.kind === "case").map(s => ({ s, n: (own ? own.get(s.id) : s).operations || 0 })).sort((a, b) => b.n - a.n).slice(0, 3).filter(r => r.n);
  const without = own ? services.filter(s => own.get(s.id).operations === null).map(s => s.label.split(":")[0].toLowerCase()) : [];   // no figure is not nought: the sums say what they lack
  show(trailBar(), el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast"), notReviewed()),
    el("p", { class: "overline" }, "Drift og utbetaling hver for seg"), el("h1", { class: "small" }, one ? "Hva koster det å drive tjenestene i " + name + "?" : "Hva koster det kommunene å drive tjenestene?"),
    el("p", { class: "lead" }, (one ? name : "Kommunene") + " brukte " + productionKroner(sum("case")) + " på å behandle saker og søknader i " + year + ", og " + productionKroner(sum("shared")) + " på administrasjon. "
      + "I tillegg ble " + productionKroner(paid) + " betalt ut til innbyggerne."),
    without.length ? el("p", {}, "Summene er uten drift for " + without.join("; ") + ", fordi tallene mangler eller ikke går opp.") : null,
    largest.length ? el("p", {}, "Mest drift i sakene: " + largest.map(r => r.s.label.split(":")[0].toLowerCase() + " (" + productionKroner(r.n) + ")").join("; ") + ".") : null,
    el("p", {}, el("strong", {}, "Vår vurdering, ikke SSBs: "), "Saksbehandling og administrasjon er stedet å lete først etter arbeid som kan automatiseres. Tallene viser hvor mye arbeidet koster, ikke hvor mye av det som kan bli borte."),
    el("ul", { class: "stats", "aria-label": "Nøkkeltall" }, tile("Saker og søknader", productionKroner(sum("case")), "drift, uten utbetalinger"), tile("Administrasjon", productionKroner(sum("shared")), "ikke fordelt på tjenestene"),
      tile("Folk møter folk", productionKroner(sum("direct")), "omsorg, skole, barnehage og mer"), tile("Betalt ut", productionKroner(paid), "stønad og tilskudd, ikke drift")),
    picker, one ? el("p", { class: "not-in-note" }, link("kommune/" + enc(code), "Hele siden for " + name), " · ", link("arbeidsbenk/" + enc(code), "Lag en sak")) : null,
    one ? productionApart(services, own, size, name) : null,
    PRODUCTION_KINDS.map(([kind, title, words]) => services.some(s => s.kind === kind) ? el("section", { class: "group", id: "p-" + kind }, el("h2", { class: "small" }, title), el("p", {}, words), productionTable(services, own, size, year, kind)) : null),
    one ? productionTry(services, own) : el("p", {}, "Velg en kommune for å se den ved siden av andre på samme størrelse, og for å prøve hva det betyr om arbeidet tar mindre tid."),
    el("section", { class: "group", id: "p-slik" }, el("h2", { class: "small" }, "Slik har vi regnet"),
      el("ul", {}, el("li", {}, "Drift er det kommunen gjør selv, og det den kjøper i stedet. Det som er betalt ut til folk, er trukket fra."),
        el("li", {}, "Drift per stykk er driften delt på antall saker, søknader, barn, elever eller brukere SSB teller."),
        el("li", {}, "I sammenligningen er bare kommuner med minst 20 saker eller brukere med. Med færre flytter én sak tallet mye.")),
      el("h3", { class: "small" }, "Dette mangler"),
      el("ul", {}, el("li", {}, "Hvor god tjenesten er, om folk fikk det de har rett på, og hvor lenge de ventet."), el("li", {}, "Hvor mye av arbeidet som er saksbehandling, og hvor mye som er samtaler med folk."),
        el("li", {}, "Hva IT-systemene til hver tjeneste koster. SSB har ikke det som eget tall."), el("li", {}, "Kostnaden for hvert enkelt krav i loven. Regnskapet gjelder hele tjenesten."), el("li", {}, "Statens del av Nav-kontorene."))),
    reviewIt(), caveats(body));
  foot(body);
}
