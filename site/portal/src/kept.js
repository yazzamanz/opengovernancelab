// ---- the decision kept (issue #470): what was chosen, why, what it rested on, and a day to look at it again ----
// A good choice can go badly and a poor one well; whoever is to learn from it must know what they knew. So the figures are kept as they were, and
// set beside the figures of today when the reader comes back. Kept in this browser alone: nothing is sent, and the page says what clearing it does.
const DECISION_KEPT = "beslutning.";
const groundsOf = sheet => sheet.facts.filter(f => f.from === "build" && f.figure).map(f => ({ id: f.id, statement: f.statement, value: f.figure.value, table: f.figure.table, column: f.figure.column, key: f.figure.key, period: f.figure.period, title: f.title, url: f.url }));
// Which figure it is: its table, column and key. Not the name it has in the proposal, which can mean another figure when the proposal is written again.
const measureOf = g => g.table && g.column && g.key ? JSON.stringify([g.table, g.column, Object.keys(g.key).sort().map(k => [k, g.key[k]])]) : null;
function keptOf(id) { try { const k = JSON.parse(keep.get(DECISION_KEPT + id) || "null"); return k && k.id === id && Array.isArray(k.grounds) && typeof k.choice === "string" ? k : null; } catch (error) { return null; } }
// What has moved since: the figure with another value, and the one there is nothing to set beside. `now` is null when the proposal is gone and nothing can be compared.
function movedSince(kept, now) {
  if (!now) return null;
  const by = new Map(now.filter(measureOf).map(g => [measureOf(g), g])), pairs = kept.grounds.map(g => ({ then: g, now: by.get(measureOf(g)) }));
  return { moved: pairs.filter(p => p.now && p.now.value !== p.then.value), lost: pairs.filter(p => !p.now).map(p => p.then), same: pairs.filter(p => p.now && p.now.value === p.then.value).length };
}
const isDue = (kept, today) => Boolean(kept && kept.again && kept.again <= today);
const todayIs = () => new Date().toLocaleDateString("sv-SE");
const AGAIN = [["", "Ikke sett noen dato"], ["6", "Om et halvt år"], ["12", "Om ett år"], ["24", "Om to år"]];   // a list and not a date field: one choice, and the keyboard passes through
// The day so many months after one: the last of the month where that month has no such day.
function monthsAfter(date, months) { const [y, m, d] = date.split("-").map(Number), last = new Date(Date.UTC(y, m - 1 + months + 1, 0)).getUTCDate(); return new Date(Date.UTC(y, m - 1 + months, Math.min(d, last))).toISOString().slice(0, 10); }
function keptText(kept, since) {
  return ["Vår beslutning, lagret " + day(kept.saved), "", "Spørsmålet: " + kept.question, "Vi valgte: " + (kept.choice || "(ikke fylt ut)"), "Hvorfor: " + (kept.why || "(ikke fylt ut)"), kept.again ? "Se på det igjen: " + day(kept.again) : null, "",
    "Tallene vi bygget på:", ...kept.grounds.map(g => "- " + g.statement + " " + g.title + ". " + g.url), "",
    ...(since && since.moved.length ? ["Endret siden:", ...since.moved.map(m => "- Da: " + m.then.statement + yearOf(m, m.then) + " Nå: " + m.now.statement + yearOf(m, m.now)), ""] : []),
    kept.good ? "Var grunnlaget godt? " + kept.good : null, kept.went ? "Hvordan gikk det? " + kept.went : null, "Setningene rundt tallene er skrevet av KI. " + (kept.mark || "")].filter(l => l !== null).join("\n");
}
// The year of the figure, said where the two are of different years: the sentence round it was written for the first.
const yearOf = (pair, g) => pair.then.period !== pair.now.period && g.period ? " (Tallet er for " + g.period + ".)" : "";
function thenAndNow(since) {
  if (!since) return el("p", {}, "Forslaget finnes ikke lenger, så vi kan ikke si om tallene har endret seg.");
  if (!since.moved.length && !since.lost.length) return el("p", {}, "Ingen av de " + number(since.same) + " tallene dere bygget på, har endret seg.");
  return el("div", {}, since.moved.length ? [el("p", {}, el("strong", {}, "Grunnlaget er endret. "), since.moved.length === 1 ? "Ett tall er endret." : number(since.moved.length) + " tall er endret."),
    el("ul", { class: "ki-points" }, since.moved.map(m => el("li", {}, el("div", {}, el("strong", {}, "Dere regnet med: "), kiTag("fakta"), " ", m.then.statement, yearOf(m, m.then)), el("div", {}, el("strong", {}, "Nå: "), kiTag("fakta"), " ", m.now.statement, yearOf(m, m.now), " ", outside(m.now.url, m.now.title))))) ] : null,
    since.lost.length ? el("p", { class: "soft" }, (since.lost.length === 1 ? "Ett" : number(since.lost.length)) + " tall kan vi ikke sammenligne lenger.") : null);
}
// The block under a comparison. `sheet` is null where the proposal is gone; then only what was kept stands here. `now` is what the build has of its figures.
function keptBlock(id, sheet, now) {
  const root = el("section", { class: "group not-in-note", id: "ta-vare-pa", "aria-label": "Ta vare på beslutningen" }), says = el("p", { role: "status", class: "soft" });
  let editing = false;
  const field = (name, words, value) => { const box = el("textarea", { id: name, rows: "3" }); box.value = value; return { box, node: el("p", {}, el("label", { for: name }, words), el("br"), box) }; };
  const store = kept => { const value = JSON.stringify(kept); keep.set(DECISION_KEPT + id, value); let there = false; try { there = localStorage.getItem("lovgraf." + DECISION_KEPT + id) === value; } catch (error) { /* told below */ } return there; };
  function form(kept) {
    const names = coursesOf(sheet).map(o => o.title), radio = names.map((title, i) => el("input", { type: "radio", name: "valgt", id: "valgt-" + i, value: title, checked: kept && kept.choice === title ? "" : null }));
    const other = kept && kept.choice && !names.includes(kept.choice) ? kept.choice : "", own = el("input", { type: "text", id: "valgt-eget", value: other });
    const why = field("valgt-hvorfor", "Hvorfor? Skriv kort hva som avgjorde.", kept ? kept.why : ""), again = el("select", { id: "valgt-dato" }, kept && kept.again ? el("option", { value: "kept" }, "Som før: " + day(kept.again)) : null, AGAIN.map(([value, words]) => el("option", { value }, words)));
    const save = () => { const chosen = radio.find(r => r.checked), choice = own.value.trim() || (chosen ? chosen.value : "");
      if (!choice) { says.textContent = "Velg hva dere bestemte, eller skriv det selv."; return; }
      const there = store({ ...(kept || {}), id, question: sheet.question, region_code: sheet.region_code, mark: sheet.mark, choice, why: why.box.value.trim(), again: again.value === "kept" ? kept.again : again.value ? monthsAfter(todayIs(), Number(again.value)) : "", saved: kept ? kept.saved : todayIs(), grounds: kept ? kept.grounds : groundsOf(sheet) });
      editing = false; draw(); says.textContent = there ? "Lagret i denne nettleseren." : "Nettleseren lot oss ikke lagre. Last det ned før du lukker siden."; };
    const choices = el("fieldset", { style: "max-width:70ch" }, el("legend", {}, "Hva valgte dere?"), radio.map((r, i) => el("p", {}, el("label", {}, r, " ", names[i]))), el("p", {}, el("label", { for: "valgt-eget" }, "Eller noe annet:"), " ", own));
    choices.addEventListener("input", () => { says.textContent = ""; });   // what was missing is being filled in
    return [el("p", {}, "Skriv ned hva dere valgte, og hvorfor. Når dere kommer tilbake, viser siden om tallene dere bygget på, har endret seg."),
      choices, why.node, el("p", {}, el("label", { for: "valgt-dato" }, "Når vil dere se på det igjen?"), " ", again),
      el("p", { class: "soft" }, "Ikke skriv navn på personer. Det lagres bare i denne nettleseren, og blir borte hvis du sletter nettleserdata. Ingenting blir sendt."), el("p", {}, el("button", { type: "button", onclick: save }, "Lagre"))];
  }
  function shown(kept) {
    const since = movedSince(kept, now), due = isDue(kept, todayIs()), good = field("gikk-grunnlag", "Var grunnlaget for valget godt?", kept.good || ""), went = field("gikk-resultat", "Hvordan gikk det?", kept.went || "");
    const down = () => { const a = el("a", { href: URL.createObjectURL(new Blob([keptText(kept, since)], { type: "text/plain;charset=utf-8" })), download: "beslutning-" + id + ".txt" }); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); };
    const remove = el("button", { type: "button", onclick: () => { if (remove.dataset.sure) { keep.set(DECISION_KEPT + id, null); draw(); says.textContent = "Slettet."; } else { remove.dataset.sure = "1"; remove.textContent = "Trykk en gang til for å slette"; } } }, "Slett");
    return [el("p", {}, "Dere valgte ", el("strong", {}, kept.choice), ", lagret " + day(kept.saved) + "."), kept.why ? el("p", {}, "Hvorfor: " + kept.why) : null,
      kept.again ? el("p", {}, due ? el("strong", {}, "Dere ville se på dette igjen " + day(kept.again) + ".") : "Dere vil se på det igjen " + day(kept.again) + ".") : null, el("h3", {}, "Da og nå"), thenAndNow(since), kept.mark && since && since.moved.length ? el("p", { class: "soft" }, "Tallene er SSBs eller regnet ut av dem. Setningene rundt dem: " + kept.mark) : null,
      due ? [el("h3", {}, "Se tilbake"), el("p", { class: "soft" }, "Et godt valg kan gå dårlig, og et dårlig valg kan gå bra. Svar på hvert spørsmål for seg."), good.node, went.node, el("p", {}, el("button", { type: "button", onclick: () => { const there = store({ ...kept, good: good.box.value.trim(), went: went.box.value.trim() }); draw(); says.textContent = there ? "Lagret i denne nettleseren." : "Nettleseren lot oss ikke lagre."; } }, "Lagre svarene"))] : null,
      el("p", { class: "row" }, el("button", { type: "button", onclick: down }, "Last ned som tekst"), " ", sheet ? el("button", { type: "button", onclick: () => { editing = true; draw(); } }, "Endre") : null, " ", remove),
      el("p", { class: "soft" }, "Bare lagret i denne nettleseren. Den som deler maskinen med deg, kan se det.")];
  }
  function draw() { const kept = keptOf(id); says.textContent = ""; root.replaceChildren(...[el("h2", { class: "small" }, kept ? "Beslutningen deres" : "Har dere bestemt dere?"), el("div", {}, kept && !editing ? shown(kept) : sheet ? (kept ? form(kept) : el("details", { class: "more" }, el("summary", {}, "Ta vare på valget deres"), form(kept))) : null), says]); }
  draw();
  return root;
}
// In a kommune's list: that something is kept, and when it is time.
const keptLine = id => { const k = keptOf(id); return k ? el("p", {}, link("decision/" + enc(id), isDue(k, todayIs()) ? "Dere ville se på dette igjen " + day(k.again) : "Dere har lagret et valg her")) : null; };
