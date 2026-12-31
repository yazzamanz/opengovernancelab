// ---- what a section said on an earlier day, before this portal began to keep the wordings (issue #578) -------------------
// For 29 laws Lexifina has put the versions together from Norsk Lovtidend, and the build shows only those that were held against the announcement.
// For the others the build takes the wordings Norsk Lovtidend prints whole, and the file names no repository. The newest version is always the text
// the portal has. A time whose wording is missing is said to be missing.
const dayBefore = text => { const d = new Date(text + "T12:00:00Z"); d.setUTCDate(d.getUTCDate() - 1); return d.toISOString().slice(0, 10); };
const actLink = act => announced("lov/" + act, actWords("lov/" + act));
// The times the section has had, newest first: { from, to, version } where the wording is known, { from, to, gap } where it is not, { from, to } where the
// number was not in the law. The newest version is not among them: it is the section's own text.
function earlierTimes(versions, gaps) {
  const out = [];
  versions.slice(0, -1).forEach((v, i) => {
    const cuts = v.text === null ? [] : gaps.filter(g => g.day >= v.from && g.day < v.to).sort((a, b) => a.day < b.day ? -1 : 1), cut = cuts[0], next = versions[i + 1];
    if (v.text === null) { out.push({ from: v.from, to: v.to, gone: v }); return; }
    if (!cut || cut.day > v.from) out.push({ from: v.from, to: cut ? cut.day : v.to, version: v, next: next.text === null ? null : next, missing: cut || null });
    cuts.forEach((g, n) => out.push({ from: g.day, to: n + 1 < cuts.length ? cuts[n + 1].day : v.to, gap: g }));
  });
  return out.reverse();
}
// What the program could not settle and an AI has read says so where it stands: a wording, that a section went out, and that an act gave no new wording.
const readByAi = (readBy, what, so = "") => " KI (" + modelName(readBy.generated_by) + ") har lest " + what + " " + day(readBy.read_on) + so + ". Ikke validert av et menneske.";
const byAiToo = (v, readBy) => v.found !== "read" ? "" : v.text === null && v.gone ? " Programmet vårt kan ikke kontrollere at en paragraf gikk ut." + readByAi(readBy, "det i kunngjøringen")
  : " Programmet vårt kunne ikke avgjøre om ordlyden er riktig." + readByAi(readBy, "den mot kunngjøringen");
function earlierLaw(kept) {
  if (!kept) return null;
  const ours = !kept.repository;   // read from Norsk Lovtidend by this project, and not by Lexifina
  const versions = kept.versions, newest = versions[versions.length - 1], times = earlierTimes(versions, kept.gaps), first = versions[0], known = times.filter(t => t.version).length;
  const moved = kept.formerly.map(f => f.day), another = t => moved.some(d => t.to <= d);   // the rule that has the number now came to it on that day: what stood there before is another rule
  const span = t => day(t.from) + " til og med " + day(dayBefore(t.to));
  // An act that took effect before the day it is dated says so itself, and Lovdata's note gives the same day (issue #1142).
  const backInTime = v => v.dated ? " Endringen gjelder fra " + day(v.from) + ", altså fra før loven som ga den. Loven er datert " + day(v.dated) + " og sier selv at den trer i kraft " + day(v.from) + "." : "";
  const made = v => [...(v.acts.length === 1 && v.acts[0] === kept.document_id.slice(4) ? ["Slik sto den i loven da den begynte å gjelde (", actLink(v.acts[0]), ")."] : ["Kom med ", v.acts.map((a, i) => [i ? i === v.acts.length - 1 ? " og " : ", " : "", actLink(a)]), "."]), backInTime(v)];
  const now = !kept.newest_is_today ? ["Den siste ordlyden " + (ours ? "vi har her" : "Lexifina har") + ", gjaldt fra " + day(newest.from) + ". Den er endret etter det, se «Hva som er endret i teksten»."]
    : !kept.in_force ? ["Paragrafen gikk ut " + day(newest.from) + "."]
    : versions.length === 1 ? ["Ordlyden har vært den samme siden " + day(newest.from) + "." + backInTime(newest)] : ["Dagens ordlyd har stått siden " + day(newest.from) + ". ", made(newest)];
  now.push(byAiToo({ ...newest, gone: !kept.in_force }, kept.read_by));
  const someByAi = kept.no_new_wording.length || versions.some(v => v.found === "read");
  return el("details", { class: "lawtext earlierlaw" }, el("summary", {}, times.length ? "Hva paragrafen sa før (" + number(known) + " " + (known === 1 ? "tidligere ordlyd" : "tidligere ordlyder") + ")" : "Ordlyden er den samme siden " + day(newest.from)),
    el("div", { class: "earlier-in" }, el("p", {}, now),
      kept.gaps.length ? el("p", {}, ours ? null : el("strong", {}, "En endring mangler. "), "Vi har ikke ordlyden for hele tiden. Det står nedenfor hvor.") : null,
      times.map(t => t.version ? el("details", { class: "earlier-one" }, el("summary", {}, span(t)),
          another(t) ? el("p", {}, el("strong", {}, "En annen regel. "), "Lovens paragrafer fikk nye numre " + day(moved[0]) + ". Dette sto i § " + kept.number + " før det.") : null,
          el("p", {}, made(t.version), byAiToo(t.version, kept.read_by)),
          t.version.title ? el("p", {}, el("strong", {}, t.version.title)) : null,
          el("div", { class: "text" }, t.version.text),
          t.next && t.next.rewritten && !moved.includes(t.to) ? el("p", {}, "Teksten under dette nummeret ble nesten helt ny " + day(t.next.from) + ". Nummeret kan ha gått over til en annen regel.")
          : t.next && !moved.includes(t.to) ? later("Vis hva som ble endret " + (t.missing && ours ? "fram til " : "") + day(t.next.from), () => [t.missing ? el("p", {}, ours ? "Her er alt som ble endret fra " + day(t.missing.day) + " til " + day(t.next.from) + ", samlet." : "Her er også endringen fra " + day(t.missing.day) + ", som mangler hos Lexifina.") : null,
            el("p", { class: "difflegend" }, el("del", {}, "Gjennomstreket"), " er tatt ut. ", el("ins", {}, "Understreket"), " er satt inn."),
            t.version.title !== t.next.title ? el("p", {}, "Tittelen: ", (wordDiff(t.version.title || "", t.next.title || "") || []).map(([kind, words]) => changedPart(kind, words))) : null,
            diffText(t.version.text, t.next.text)]) : null)
        : t.gap ? el("div", { class: "earlier-gap" }, el("p", {}, el("strong", {}, span(t) + ": ordlyden mangler. "), "Paragrafen ble endret med ", actLink(t.gap.act), !ours ? ", men Lexifina har ikke tatt med endringen. Kunngjøringen sier:" : t.gap.quote ? ". Kunngjøringen sier:" : ". Programmet vårt fant ikke hvordan i kunngjøringen."),
            t.gap.quote ? el("blockquote", {}, t.gap.quote) : null, el("p", {}, ours ? "Hele paragrafen, slik den lød i denne tiden, har vi ikke." : "Derfor viser vi ingen tekst for denne tiden."))
        : el("p", {}, el("strong", {}, span(t) + ": "), "ingen paragraf hadde dette nummeret.", t.gone ? byAiToo({ ...t.gone, gone: true }, kept.read_by) : "")),
      kept.formerly.length ? el("p", {}, "Innholdet sto før " + day(kept.formerly[0].day) + " helt eller delvis i § " + [...new Set(kept.formerly.map(f => f.number))].join(" og § ") + ".") : null,
      first.from > kept.since ? el("p", {}, "Fra " + day(kept.since) + " til " + day(first.from) + " gjaldt det ingen § " + kept.number + " i loven.") : null,
      kept.no_new_wording.length ? el("p", {}, "Lovdata nevner også ", kept.no_new_wording.map((a, i) => [i ? ", " : "", actLink(a)]), " blant endringene. Vi viser ingen ny ordlyd derfra." + readByAi(kept.read_by, kept.no_new_wording.length > 1 ? "kunngjøringene" : "kunngjøringen", " og mener at paragrafen ikke fikk nye ord")) : null,
      ours ? el("p", { class: "soft" }, "Teksten før " + day(kept.since) + " har vi ikke. Kilde: Norsk Lovtidend hos Lovdata (NLOD 2.0). Et program har hentet ordlydene derfra og tar bare med dem som står der i sin helhet. Det er ingen offisiell utgave. Trenger du ordlyden i en sak, så les kunngjøringen.")
      : el("p", { class: "soft" }, "Teksten før " + day(kept.since) + ", fra loven som gjaldt da, har vi ikke. Kilder: Norsk Lovtidend hos Lovdata (NLOD 2.0), og ", outside(kept.repository + "/blob/" + kept.source, "Lexifina"),
        " (CC0 1.0), som har satt sammen ordlydene fra kunngjøringene. " + (someByAi ? "Et program har kontrollert dem mot kunngjøringene, men kunne ikke avgjøre alt. Resten er lest av KI og ikke validert av et menneske, og det står der det gjelder." : "Vi har kontrollert dem mot kunngjøringene med et program.") + " Det er ingen offisiell utgave. Trenger du ordlyden i en sak, så les kunngjøringen.")));
}
// A part that is made when the reader opens it: comparing many wordings at once would hold the page up.
function later(words, make) {
  const box = el("details", { class: "earlier-diff" }, el("summary", {}, words));
  box.addEventListener("toggle", () => { if (box.open && box.children.length === 1) box.append(el("div", {}, make())); });
  return box;
}
