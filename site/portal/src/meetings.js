// ---- the political meetings of a kommune: what comes, and what the council just had on its table (issue #822). ----------------------------
// The rows are read from the kommune's own calendar when the portal is built, so the reader's own day decides what is still to come.
const MEETINGS_FIRST = 6;
const isoDay = d => d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
const mattersCount = n => n === 1 ? "1 sak" : number(n) + " saker";
function meetingLine(m) {
  const left = m.matters_listed - m.matters.length;
  return el("li", {}, outside(m.url, m.body), " " + day(m.held_on) + (m.starts_at ? " kl. " + m.starts_at.replace(":", ".") : ""),
    m.matters_listed ? el("div", { class: "soft" }, mattersCount(m.matters_listed) + " på sakslisten") : null,
    m.matters.length ? el("ul", {}, m.matters.map(t => el("li", {}, t))) : null,
    m.matters.length && left ? el("div", { class: "soft" }, mattersCount(left) + " til er ikke vist her. De kan gjelde enkeltpersoner eller eiendommer, eller er faste poster. ", outside(m.url, "Se hele sakslisten")) : null);
}
// Why no program can read the meetings, in words for the page and for the letter. Often the supplier has set it, and the kommune may not know.
const STOPPED = {
  system: ["Systemet som kommunen bruker til møter og saker, stenger for programmer.", "Systemet som sakene ligger i, stenger for programmer."],
  leads_on: ["Kommunens møteside fører videre til et system som stenger for programmer.", "Siden fører videre til et system som stenger for programmer."],
  own_site: ["Kommunens nettsted stenger møtesiden for programmer.", "Nettstedet stenger denne siden for programmer."],
};
// The systems whose robots.txt was read and closes them to every program. Others turn programs away in other ways, and the letter then does not name the file.
const ROBOTS_READ = ["elementscloud.no", "innsynpluss.onacos.no", "opengov.360online.com"];
const saysInRobots = source => source.stopped_by === "own_site" || source.stopped_by === "system" && ROBOTS_READ.some(h => ("." + new URL(source.url).hostname).endsWith("." + h));
const letterTo = (name, source) => ({
  subject: "Kan programmer få lese møteplanen og sakslistene i " + name + "?",
  body: ["Hei,", name + " legger ut politiske møter og sakslister på nettet: " + source.url,
    STOPPED[source.stopped_by][1] + (saysInRobots(source) ? " Det står i filen robots.txt." : "") + " Derfor kan ikke åpne tjenester vise innbyggerne hvilke saker som skal opp." + (source.stopped_by === "own_site" ? "" : " Ofte er det leverandøren som har valgt dette, ikke kommunen."),
    "Kan dere åpne møteplanen og sakslistene for programmer" + (source.stopped_by === "own_site" ? "?" : ", eller be leverandøren om å gjøre det?") + " Det gjelder bare det som alt er offentlig.", "Vennlig hilsen"].join("\n\n"),
});
function stoppedNote(name, source) {
  const letter = letterTo(name, source), says = el("span", { role: "status", class: "soft" });
  return [el("p", {}, el("strong", {}, STOPPED[source.stopped_by][0]), " Derfor kan vi ikke vise hvilke saker som kommer opp i " + name + "." + (source.stopped_by === "own_site" ? "" : " Ofte er det leverandøren som har valgt dette, og kommunen vet det kanskje ikke.")),
    el("p", {}, outside(source.url, "Åpne møtene og sakene selv")),
    el("details", { class: "servicegroup not-in-note" }, el("summary", {}, "Be kommunen om å åpne for programmer"),
      el("p", {}, "Her er en ferdig e-post. Du sender den selv, og kan endre den først. Adressen til kommunen finner du på ", outside(source.found_on, "kommunens nettsted"), "."),
      el("p", {}, el("strong", {}, letter.subject)), letter.body.split("\n\n").map(t => el("p", {}, t)),
      el("p", {}, el("a", { class: "open", href: "mailto:?subject=" + encodeURIComponent(letter.subject) + "&body=" + encodeURIComponent(letter.body.replaceAll("\n", "\r\n")) }, "Åpne i e-post"), " ",
        el("button", { type: "button", onclick: async () => { says.textContent = await toClipboard(letter.subject + "\n\n" + letter.body) ? "Kopiert" : "Nettleseren lot oss ikke kopiere. Merk teksten og kopier den selv."; } }, "Kopier teksten"), " ", says))];
}
function politicalMeetings(name, meetings, sources, today = isoDay(new Date())) {
  const source = (sources || []).find(s => s.kind === "meetings"), rows = meetings || [], coming = rows.filter(m => m.held_on >= today), past = rows.filter(m => m.held_on < today && m.matters.length).sort((a, b) => a.held_on.localeCompare(b.held_on)).slice(-1);
  if (!coming.length && !past.length && !(source && source.stopped_by)) return null;
  const [first, rest] = [coming.slice(0, MEETINGS_FIRST), coming.slice(MEETINGS_FIRST)];
  return el("section", { class: "group", id: "k-moter", tabindex: "-1" }, el("h2", { class: "small" }, "Politiske møter i " + name),
    !rows.length ? stoppedNote(name, source) : [
      first.length ? [el("h3", {}, "Neste møter"), el("ul", { class: "list" }, first.map(meetingLine)),
        rest.length ? el("details", { class: "servicegroup" }, el("summary", {}, "Flere møter (" + rest.length + ")"), el("ul", { class: "list" }, rest.map(meetingLine))) : null] : null,
      past.length ? [el("h3", {}, "Nylig behandlet"), el("ul", { class: "list" }, past.map(meetingLine))] : null,
      el("p", { class: "soft" }, "Lest i ", source ? outside(source.url, "kommunens egen møtekalender") : "kommunens egen møtekalender", " " + day(rows[0].read_on) + ". Møter kan være flyttet siden. Et program velger hvilke saker som vises, og ingen har kontrollert utvalget. ", notReviewed())]);
}
