// ---- schools, nursing homes and critical infrastructure in the zones for flood, landslide, quick clay and storm surge (issues #769 and #820): the country, and one kommune on a map ----
// The figures and the shapes come from data/farekart.json and data/farekart/<code>.json, made by the connector hazard_map once a week. Two things are
// said wherever a reader can meet them: a place nobody has mapped is not a safe place, and a building in a zone is something to look into, not proof of danger.
// A program has held the registers against the maps. Nothing here is measured on the spot, and no kommune is ranked.
const hazardMap = (() => {
const HAZARDS = { flood: "Flom", surge: "Stormflo", slide: "Skred", clay: "Kvikkleire" };
const KINDS = { school: ["skole", "skoler", "Skole"], nursing_home: ["sykehjem", "sykehjem", "Sykehjem"], hospital: ["sykehus", "sykehus", "Sykehus"], fire_station: ["brannstasjon", "brannstasjoner", "Brannstasjon"],
  police: ["politistasjon", "politistasjoner", "Politistasjon"], town_hall: ["rådhus", "rådhus", "Rådhus"], airport: ["flyplass", "flyplasser", "Flyplass"] };
const CARE = ["school", "nursing_home"], READY = ["hospital", "fire_station", "police", "town_hall", "airport"];   // where many people must be got out, and what society must have in a crisis
const NETS = { rail: "Jernbane", road: "Europavei og riksvei" }, LINE_HAZARDS = ["flood", "slide", "clay"];
const DSB = "https://www.dsb.no/siteassets/rapporter-og-publikasjoner/rapporter/kiks-2_januar.pdf", CRISES = "https://dsb.no/siteassets/rapporter-og-publikasjoner/rapporter/analyser-av-krisescenarioer-2019.pdf", HANS = "https://www.dsb.no/siteassets/rapporter-og-publikasjoner/rapporter/evalueringsrapport_hans.pdf";
// DSB's fourteen critical functions, in its order: what of each stands on the map, or why nothing does. A function that is left out is said, never passed over.
const CRITICAL = [["Styring og kriseledelse", ["town_hall"]], ["Forsvar", null, "Vises ikke. Vi har ikke funnet åpne kart over det."], ["Lov og orden", ["police"]], ["Helse og omsorg", ["hospital", "nursing_home"]], ["Redningstjeneste", ["fire_station"]],
  ["IKT-sikkerhet i sivil sektor", null, "Vises ikke. Vi har ikke funnet åpne kart over det."], ["Natur og miljø", null, "Gjelder varsling av vær, flom og skred, og vern mot forurensning. Vi har ingen steder å vise."], ["Forsyningssikkerhet", null, "Mat og drivstoff er ikke med ennå."],
  ["Vann og avløp", null, "Ikke med ennå. Små vannverk er skjermet i de åpne kartene."], ["Finansielle tjenester", null, "Vises ikke. Vi har ikke funnet åpne kart over det."], ["Kraftforsyning", "power"],
  ["Elektroniske kommunikasjonsnett og -tjenester", null, "Vises ikke. Vi har ikke funnet åpne kart over mobil- og fibernettet."], ["Transport", ["airport", "rail", "road"]], ["Satellittbaserte tjenester", null, "Vises ikke. Vi har ikke funnet åpne kart over det."]];
const COARSE_MAPS = { flom: "flom", kvikkleire: "kvikkleireskred", snoskred: "snøskred", steinsprang: "steinsprang", jordskred: "jord- og flomskred" };
const LOOK_INTO = ["near", "coarse", "beyond"];
const LEGEND = [["flood", "Flom", "Flom i elv og innsjø. NVE har regnet ut hvor langt vannet går."], ["surge", "Stormflo", "Høy sjø ved uvær. Tegnet bare der sonen treffer et av stedene på kartet."],
  ["slide", "Skred", "Snøskred, steinsprang og jordskred i bratt terreng."], ["clay", "Kvikkleire", "Soner der det kan være kvikkleire som kan rase ut."]];
const RULES = ["https://www.dibk.no/regelverk/byggteknisk-forskrift-tek17/7/7-2", "https://www.dibk.no/regelverk/byggteknisk-forskrift-tek17/7/7-3"];
const SVG = "http://www.w3.org/2000/svg", MOST_ZOOM = 1.2;   // metres to a pixel at the closest: the lines are drawn to about eight metres, so closer would promise too much
const svg = (tag, attrs, ...inside) => { const node = document.createElementNS(SVG, tag); for (const [k, v] of Object.entries(attrs || {})) if (v !== null && v !== undefined) node.setAttribute(k, v); node.append(...inside.flat().filter(Boolean)); return node; };
const states = p => Object.values(p.hazards).map(h => h.state), inZone = p => states(p).includes("in"), lookInto = p => !inZone(p) && states(p).some(s => LOOK_INTO.includes(s));
const several = (n, kind) => number(n) + " " + KINDS[kind][n === 1 ? 0 : 1], both = (t, key) => t.school[key] + t.nursing_home[key];
const ready = (t, key) => READY.reduce((sum, kind) => sum + (t[kind] ? t[kind][key] : 0), 0), some = (t, key, kinds) => kinds.filter(kind => t[kind] && t[kind][key]).map(kind => several(t[kind][key], kind));
// Lengths in kilometres. Under ten they have one decimal, and what is more than nothing is never written as 0.
const km = metres => metres > 0 && metres < 100 ? "under 0,1" : (metres / 1000).toLocaleString("nb-NO", { maximumFractionDigits: metres < 10000 ? 1 : 0 });
const lengths = (rows, key) => { const out = { rail: 0, road: 0 }; for (const n of rows || []) out[n.kind] += n[key]; return out; };
const words = list => list.length < 2 ? list.join("") : list.slice(0, -1).join(", ") + " og " + list.at(-1);

async function data(path) {
  const lost = () => Object.assign(new Error("Vi fikk ikke hentet farekartet."), { failed: true });
  const answer = await fetch("data/" + path).catch(() => { throw lost(); });
  if (answer.status === 404) return null;
  if (!answer.ok) throw lost();
  if (!(answer.headers.get("content-type") || "").includes("json")) return null;   // a host that answers an unknown address with the front page
  return answer.json().catch(() => { throw lost(); });
}

// ---- what the maps say of one place, in words -----------------------------------------------------------------
function level(hazard, h) {
  if (hazard === "clay") return "NVE har gitt sonen faregrad " + h.level.toLowerCase();
  const climate = h.level.endsWith("k"), years = number(Number(h.level.replace("k", "")));
  return hazard === "slide" ? "der det er minst 1/" + h.level + " sannsynlighet for skred hvert år"
    : (hazard === "surge" ? "som en stormflo kan nå" : "som en flom kan nå") + " omtrent én gang på " + years + " år" + (climate ? ", med klimaet vi venter i år 2100" : "");
}
const SHORT = { in: "i sone", beyond: "i sone for noe mer sjeldent", near: "nær en sone", coarse: "kan være utsatt, ikke kartlagt nøye", open: "ikke kartlagt", unknown: "fikk ikke svar", clear: "utenfor sonene" };
// The counties whose storm surge could not be read last time (issue #850). A place there is not known to be outside, and it is said wherever storm surge is.
const surgeGap = c => (c.surge_missing || []).length ? "Stormflo kunne ikke leses for " + words(c.surge_missing.map(m => m.name)) + " (" + day(c.surge_missing[0].on) + ")." : null;
const short = (hazard, h) => hazard === "surge" && h.state === "unknown" ? "ikke kjent" : SHORT[h.state];
function said(hazard, h, kind) {
  const name = HAZARDS[hazard].toLowerCase(), asked = hazard === "clay" ? "" : " Det er mer sjeldent enn det nye " + KINDS[kind][1] + " må tåle.";
  if (h.state === "in") return [hazard === "clay" ? "Ligger i en kvikkleiresone. " + level(hazard, h) + "." : "Ligger i en sone " + level(hazard, h) + ".", h.points > 1 ? " Det gjelder " + number(h.points) + " av byggene." : ""];
  if (h.state === "beyond") return ["Ligger i en sone " + level(hazard, h) + "." + asked];
  if (h.state === "near") return ["Ligger utenfor, men bare " + number(h.metres) + " meter fra en sone. Vi måler fra ett punkt i bygget, så en vegg kan stå nærmere."];
  if (h.state === "coarse") return ["Stedet er ikke kartlagt nøye. NVEs grove kart sier at det kan være fare for " + words(h.maps.map(m => COARSE_MAPS[m])) + ". Noen bør se nærmere på det."];
  if (h.state === "open") return [hazard === "clay" ? "Ikke i en kjent sone. Det kan likevel være kvikkleire her, for NVE har ikke funnet alt." : "Ingen har kartlagt faren for " + name + " nøye her. NVEs grove kart viser ingen fare. Det betyr ikke at stedet er trygt."];
  if (h.state === "unknown" && hazard === "surge") return ["Ikke kjent. Kartverkets fil med stormflo for fylket kunne ikke leses, så vi vet ikke om stedet ligger i en sone."];
  if (h.state === "unknown") return ["Ikke kartlagt nøye, og vi fikk ikke svar fra NVEs grove kart. Vi vet altså ikke."];
  return [hazard === "surge" ? "Utenfor sonene Kartverket har regnet ut for hele kysten." : hazard === "clay" ? "NVE har sett på stedet og ikke funnet fare for et stort kvikkleireskred." : "Kartlagt, og utenfor sonene for det nye " + KINDS[kind][1] + " må tåle."];
}
// Which of flood and landslide nobody has looked into in full at this place. Storm surge is worked out for the whole coast, and quick clay can be anywhere.
const unmapped = p => ["flood", "slide"].filter(h => ["open", "coarse", "unknown"].includes(p.hazards[h].state)).map(h => HAZARDS[h].toLowerCase());
const tags = p => Object.entries(HAZARDS).filter(([k]) => ["in", ...LOOK_INTO, ...(k === "surge" ? ["unknown"] : [])].includes(p.hazards[k].state)).map(([k, name]) => el("span", { class: "tag " + (p.hazards[k].state === "in" ? "strong" : "") }, el("span", { class: "fk-swatch fk-" + k, "aria-hidden": "true" }), name + ": " + short(k, p.hazards[k])));

const twoTraps = () => el("div", { class: "fk-traps" },
  el("p", {}, el("strong", {}, "«Ikke kartlagt» betyr ikke trygt."), " Store deler av landet er ikke kartlagt nøye. Mangler det en sone på kartet, kan det være fordi ingen har sett etter."),
  el("p", {}, el("strong", {}, "«I sone» er ikke et bevis på fare."), " Det er et sted noen bør se nærmere på. Bygget kan være sikret eller ligge høyt nok uten at kartet viser det, og kartet kan være eldre enn bygget."));

const sourceList = country => el("section", { id: "fk-kilder" }, el("h2", {}, "Kildene"),
  el("ul", { class: "list" }, country.sources.map(s => el("li", {}, outside(s.url, s.publisher + ": " + s.title)))),
  el("p", { class: "soft" }, "Kart og registre er hentet " + day(country.read_on) + ". Et program har sammenlignet dem. Ingen har vært på stedet, og kommunen kan vite mer enn kartene viser."));

// Under the heading: one link for each publisher. Every map and register stands with its own link last on the page.
const sourceLine = c => { const first = new Map(); for (const s of c.sources) if (!first.has(s.publisher)) first.set(s.publisher, s.url);
  return el("p", { class: "soft sources" }, "Kilder: ", [...first].map(([name, url], i) => [i ? " · " : "", outside(url, name)]), ". Hentet " + day(c.read_on) + "."); };
const yardstick = () => el("details", { class: "more" }, el("summary", {}, "Slik har vi gjort det"),
  el("p", {}, "Vi bruker kravene til nye bygg som målestokk. En ny skole skal stå trygt for en flom som kommer omtrent én gang på 200 år, og et nytt sykehjem for en som kommer én gang på 1000 år. Sykehus, brannstasjoner og politistasjoner har samme krav som sykehjem. Vi bruker det samme for flyplasser, og regner et rådhus som et kontorbygg, med samme krav som en skole. Alle skal stå trygt for skred som har 1/5000 sannsynlighet hvert år. ",
    outside(RULES[0], "Se kravene til flom og stormflo"), " og ", outside(RULES[1], "kravene til skred"), " hos DiBK. Kravene gjelder ikke for bygg som alt står der. Et bygg som er avgjørende for beredskapen i en region eller hele landet, skal ikke stå i et område som kan bli oversvømt. Vi vet ikke hvilke bygg det gjelder."),
  el("p", {}, "Skolene er de som er i drift i Nasjonalt skoleregister, både grunnskoler og videregående. Sykehjemmene er de som er registrert som sykehjem i Enhetsregisteret. Kjøkken, vaskerier og kontorer er registrert på samme måte. Vi har tatt ut dem som har det i navnet, men noen kan være igjen. Barnehager og omsorgsboliger er ikke med."),
  el("p", {}, "Sykehus og politistasjoner er de som har det i navnet i Enhetsregisteret. Rådhuset er adressen kommunen er registrert på. Brannstasjonene har vi fra DSB, og flyplassene fra Avinor. Flyplasser som andre eier, er ikke med. For flyplasser ser vi på terminalen, tårnet og midten av rullebanen, ikke på hele rullebanen."),
  el("p", {}, "For jernbane, europaveier og riksveier måler vi hvor mange meter som ligger i en sone for flom omtrent én gang på 200 år, også med klimaet i år 2100, for skred med minst 1/1000 sannsynlighet hvert år, eller for kvikkleire. Den grensen har vi valgt selv. Tunneler er ikke regnet med. En bro over en elv ligger i flomsonen på kartet, også når den er bygd høyt nok. Stormflo, fylkesveier og kommunale veier er ikke med."),
  el("p", {}, "Vi leter etter bygg av riktig type i Matrikkelen innen 300 meter fra adressen, og ser på hvert bygg. Hvert bygg er ett punkt. Finner vi ikke noe bygg, bruker vi adressen, og det står ved stedet."),
  el("p", {}, "Der NVE ikke har kartlagt nøye, spør vi NVEs grove kart. De er laget av en datamaskin ut fra terrenget og viser hvor det kan være fare."));

// ---- AI's part: what to clear up first, and four ways to go, each with something for and against --------------
const claims = rows => el("ul", {}, rows.map(c => el("li", {}, c.text, " ", el("span", { class: "soft" }, "(", c.sections.map((s, i) => [i ? ", " : "", link("section/" + enc(s.section_id), sectionName(s))]), ")"))));
const sectionName = s => docName(s.document_title, s.document_short_title) + " § " + s.section_number;
const WAYS = { plan: "Lag og øv på en plan for å få alle ut", survey: "Få stedet kartlagt nøye", protect: "Sikre bygget eller området", move: "Velg et tryggere sted neste gang dere bygger" };
function aiPart(texts) {
  const { questions, ways } = texts ? texts.data : { questions: [], ways: [] };
  return [questions.length ? kiBlock("proposal", questions[0], { id: "fk-sporsmal", about: "til hva kommunen bør avklare" }, el("h2", { class: "small" }, "Avklar dette først"), claims(questions)) : null,
    ways.length ? kiBlock("proposal", ways[0], { id: "fk-tiltak", about: "til hva kommunen kan gjøre" }, el("h2", { class: "small" }, "Fire ting kommunen kan gjøre"),
      el("p", {}, "Tiltakene kan brukes sammen. Rekkefølgen sier ikke hva som er best, og teksten er den samme for alle kommuner."),
      el("div", { class: "fk-ways" }, ways.map(w => el("section", {}, el("h3", {}, WAYS[w.id]), el("p", { class: "fk-side" }, "Taler for"), claims(w.for), el("p", { class: "fk-side" }, "Taler mot"), claims(w.against))))) : null];
}

// ---- the map -------------------------------------------------------------------------------------------------
// The numbers of a line are whole metres: the first point, then the step to each next one; y grows upwards, and down on the screen.
const line = (n, high, close) => { let d = "M" + n[0] + " " + (high - n[1]) + "l"; for (let i = 2; i < n.length; i += 2) d += n[i] + " " + -n[i + 1] + " "; return d + (close ? "z" : ""); };
const shape = (rings, high) => rings.map(r => line(r, high, true)).join("");

// A drawing that is moved with the mouse or two fingers and zoomed with the buttons. `drawn` is told how many metres there are to a pixel, so that marks and hatching keep their size.
function movable(picture, whole, name, drawn) {
  let at = [...whole], moved = false;
  const box = el("div", { class: "fk-map" }, picture), fingers = new Map();
  const set = to => {
    const width = box.clientWidth || 600, high = box.clientHeight || 420, least = Math.min(width * MOST_ZOOM, whole[2]), most = Math.max(whole[2], whole[3] * width / high);
    const w = Math.max(least, Math.min(most, to[2])), h = w * high / width, mid = [to[0] + to[2] / 2, to[1] + to[3] / 2].map((c, i) => Math.max(whole[i], Math.min(whole[i] + whole[i + 2], c)));
    moved = w < most;
    at = [mid[0] - w / 2, mid[1] - h / 2, w, h];
    picture.setAttribute("viewBox", at.map(v => v.toFixed(1)).join(" "));
    drawn(w / width);
  };
  const everything = () => set([whole[0] - 1e9 + whole[2] / 2, whole[1], 2e9, whole[3]]);   // as much as the whole asks for: set() holds it to that
  const zoom = (by, on) => { const [px, py] = on || [.5, .5]; set([at[0] + at[2] * px * (1 - by), at[1] + at[3] * py * (1 - by), at[2] * by, at[3] * by]); };
  const place = event => { const r = box.getBoundingClientRect(); return [(event.clientX - r.left) / r.width, (event.clientY - r.top) / r.height]; };
  picture.addEventListener("pointerdown", event => { fingers.set(event.pointerId, place(event)); });
  picture.addEventListener("pointermove", event => {
    const before = fingers.get(event.pointerId), now = place(event);
    if (!before) return;
    if (event.pointerType === "touch" && fingers.size === 2) {
      const other = [...fingers].find(([id]) => id !== event.pointerId)[1], apart = p => Math.hypot(p[0] - other[0], p[1] - other[1]);
      if (apart(now) > .02) zoom(apart(before) / apart(now), other);
    } else if (event.pointerType !== "touch") {
      if (!picture.hasPointerCapture(event.pointerId) && Math.hypot(now[0] - before[0], now[1] - before[1]) < .006) return;   // a press on a mark is no move
      picture.setPointerCapture(event.pointerId);
      set([at[0] - (now[0] - before[0]) * at[2], at[1] - (now[1] - before[1]) * at[3], at[2], at[3]]);
    }
    fingers.set(event.pointerId, now);
  });
  for (const ended of ["pointerup", "pointercancel", "pointerleave"]) picture.addEventListener(ended, event => fingers.delete(event.pointerId));
  picture.addEventListener("wheel", event => { if (!event.ctrlKey && !event.metaKey) return; event.preventDefault(); zoom(event.deltaY > 0 ? 1.2 : 1 / 1.2, place(event)); }, { passive: false });
  const step = (dx, dy) => set([at[0] + at[2] * dx, at[1] + at[3] * dy, at[2], at[3]]);
  const button = (sign, what, act) => el("button", { type: "button", "aria-label": what, title: what, onclick: act }, sign);
  const tools = el("div", { class: "fk-tools", role: "group", "aria-label": "Flytt og zoom i " + name }, button("+", "Zoom inn", () => zoom(1 / 1.6)), button("−", "Zoom ut", () => zoom(1.6)),
    button("←", "Flytt mot vest", () => step(-.25, 0)), button("→", "Flytt mot øst", () => step(.25, 0)), button("↑", "Flytt mot nord", () => step(0, -.25)), button("↓", "Flytt mot sør", () => step(0, .25)), el("button", { type: "button", onclick: () => everything() }, "Vis alt"));
  if (window.ResizeObserver) new ResizeObserver(() => { if (box.clientWidth) { if (moved) set(at); else everything(); } }).observe(box);
  requestAnimationFrame(everything);
  return { box, tools, goTo: (x, y, metres) => set([x - metres / 2, y - metres / 2, metres, metres]) };
}

// The hatching of each zone has its own direction, so that two zones can be told apart without the colour.
function hatching() {
  const of = { flood: ["M0 4H8", 0], surge: ["M0 4H8M4 0V8", 0], slide: ["M0 4H8", 60], clay: ["M2 2h1.6v1.6h-1.6zM6 6h1.6v1.6h-1.6z", 0] };
  const patterns = Object.entries(of).map(([k, [d, turn]]) => Object.assign(svg("pattern", { id: "fk-p-" + k, width: 8, height: 8, patternUnits: "userSpaceOnUse", class: "fk-" + k }, svg("path", { d, class: k === "clay" ? "fk-dot" : "fk-line" })), { turn }));
  return { defs: svg("defs", {}, patterns), scale: metres => patterns.forEach(p => p.setAttribute("patternTransform", `rotate(${p.turn}) scale(${metres})`)) };
}
// A school is round, a nursing home is square, and what society needs in a crisis is a square on its corner. Filled is in a zone, with a dot is to be looked into, and small is neither.
const mark = (kind, state) => svg("g", { class: "fk-mark fk-is-" + state }, svg("circle", { r: 14, class: "fk-press" }), kind === "school" ? svg("circle", { r: state === "other" ? 4 : 7 }) : svg("rect", { transform: READY.includes(kind) ? "rotate(45)" : null, x: state === "other" ? -3.5 : -6.5, y: state === "other" ? -3.5 : -6.5, width: state === "other" ? 7 : 13, height: state === "other" ? 7 : 13 }), state === "look" ? svg("circle", { r: 2.4, class: "fk-middle" }) : null);
const markKey = (kind, state, text) => el("li", {}, (() => { const s = svg("svg", { viewBox: "-10 -10 20 20", width: 20, height: 20, "aria-hidden": "true" }, mark(kind, state)); return s; })(), text);

// The stretches of railway and main road that are in a zone: a dark line with the colour of the hazard in it, so that it is seen on the hatching too.
const exposed = (rows, draw) => ["fk-hit", "fk-hit fk-in fk-"].flatMap((cls, i) => rows.map(row => { const [hazard, r] = row.slice(-2); return svg("path", { d: draw(r), class: i ? cls + hazard : cls }); }));
const lineKey = (cls, text) => el("li", {}, svg("svg", { viewBox: "0 0 26 20", width: 26, height: 20, "aria-hidden": "true" }, cls.map(c => svg("path", { d: "M1 10H25", class: c }))), text);

function kommuneMap(k, pressed) {
  const [wide, high] = k.size, hatch = hatching(), layers = {}, z = k.zones;
  const area = (rows, cls) => rows.length ? svg("path", { d: rows.map(rings => shape(rings, high)).join(""), class: cls, "fill-rule": "evenodd" }) : null;
  const zone = (name, rows, look, rare) => svg("g", {}, area(rows, "fk-zone fk-" + look + (rare ? " fk-rare" : "")));
  layers.flood = svg("g", {}, zone("flood_rare", z.flood_rare, "flood", true), zone("flood", z.flood, "flood"));
  for (const name of ["surge", "slide", "clay"]) layers[name] = zone(name, z[name], name);
  layers.mapped = svg("g", {}, area(k.mapped.flood, "fk-mapped fk-flood"), area(k.mapped.slide, "fk-mapped fk-slide"));
  const marks = k.places.map(p => { const state = inZone(p) ? "in" : lookInto(p) ? "look" : "other", m = mark(p.kind, state); m.at = p.at[0]; m.order = ["other", "look", "in"].indexOf(state);
    m.append(svg("title", {}, p.name + ", " + KINDS[p.kind][0])); m.addEventListener("click", () => pressed(p)); return m; }).sort((a, b) => a.order - b.order);
  // Each building of a place is held against the zones, so the others stand on the map too, as small dots.
  const others = k.places.flatMap(p => p.at.slice(1).map(at => { const m = svg("g", {}, svg("circle", { r: 3, class: "fk-other" })); m.at = at; return m; }));
  const names = k.base.names.map(([x, y, size, text]) => { const t = svg("text", { class: "fk-name", "text-anchor": "middle" }, text); t.at = [x, y]; t.size = size; return t; }).sort((a, b) => a.size - b.size);
  const picture = svg("svg", { role: "img", "aria-label": "Kart over " + k.name + " med faresoner, skoler, sykehjem og viktig infrastruktur. Det samme står i listen under kartet." }, hatch.defs, svg("clipPath", { id: "fk-edge" }, svg("rect", { x: 0, y: 0, width: wide, height: high })),
    svg("rect", { x: 0, y: 0, width: wide, height: high, class: "fk-land" }), area(k.base.built, "fk-built"), area(k.base.sea, "fk-water"), area(k.base.lakes, "fk-water"),
    svg("g", { class: "fk-roads", "clip-path": "url(#fk-edge)" }, k.base.roads.F.map(r => svg("path", { d: line(r, high), class: "fk-road" })), k.base.roads.E.map(r => svg("path", { d: line(r, high), class: "fk-road fk-main" })), (k.base.rail || []).map(r => svg("path", { d: line(r, high), class: "fk-road fk-rail" }))),
    svg("g", { "clip-path": "url(#fk-edge)" }, layers.mapped, layers.flood, layers.surge, layers.slide, layers.clay, layers.net = svg("g", {}, exposed(k.exposed || [], r => line(r, high)))), svg("path", { d: shape(k.outline, high), class: "fk-border" }), svg("g", {}, names), svg("g", {}, others), svg("g", {}, marks));
  const map = movable(picture, [0, 0, wide, high], "kartet over " + k.name, metres => {
    hatch.scale(metres);
    for (const m of [...others, ...marks]) m.setAttribute("transform", `translate(${m.at[0]} ${high - m.at[1]}) scale(${metres})`);
    // The large names first. A name stands at its place, or a little above or below when a mark or another name is there; with no room it waits until the reader comes closer.
    const taken = marks.map(m => [m.at[0] / metres, (high - m.at[1]) / metres, 9, 9]);
    for (const t of names) {
      const x = t.at[0] / metres, y = (high - t.at[1]) / metres - 4, half = t.textContent.length * 3.7, up = [0, -14, 14, -26, 26].find(d => !taken.some(([a, b, w, h]) => Math.abs(a - x) < w + half && Math.abs(b - y - d) < h + 8));
      t.style.display = up === undefined ? "none" : ""; if (up !== undefined) taken.push([x, y + up, half, 8]);
      t.setAttribute("transform", `translate(${t.at[0]} ${high - t.at[1] + (up || 0) * metres}) scale(${metres})`);
    }
  });
  const swatch = name => el("span", { class: "fk-swatch fk-" + name, "aria-hidden": "true" });
  const choose = (name, label, about) => el("label", {}, el("input", { type: "checkbox", checked: "", "data-layer": name }), swatch(name), el("span", {}, el("strong", {}, label), about ? el("span", { class: "soft" }, " " + about) : null));
  const choices = el("fieldset", { class: "fk-choices" }, el("legend", {}, "Vis på kartet"), LEGEND.map(([name, label, about]) => choose(name, label, name === "surge" && surgeGap(k) ? about + " " + surgeGap(k) : about)), choose("mapped", "Kartlagt nøye", "Stiplet linje rundt stedene NVE har kartlagt for flom eller skred. Utenfor linjen vet vi lite."),
    (k.exposed || []).length ? choose("net", "Vei og bane i sone", "Jernbane, europavei og riksvei som ligger i en sone. Tunneler er ikke med.") : null);
  choices.addEventListener("change", event => { layers[event.target.dataset.layer].style.display = event.target.checked ? "" : "none"; });
  const key = el("ul", { class: "fk-key" }, markKey("school", "other", "Skole"), markKey("nursing_home", "other", "Sykehjem"), k.network ? markKey("hospital", "other", "Sykehus, brannstasjon, politi, rådhus eller flyplass") : null, markKey("school", "in", "Stort og fylt: i sone"), markKey("school", "look", "Stort med prikk: se nærmere på"),
    (k.base.rail || []).length ? lineKey(["fk-road fk-rail"], "Jernbane") : null, (k.exposed || []).length ? lineKey(["fk-hit", "fk-hit fk-in fk-flood"], "Vei eller bane i sone") : null, el("li", {}, svg("svg", { viewBox: "-10 -10 20 20", width: 20, height: 20, "aria-hidden": "true" }, svg("circle", { r: 3, class: "fk-other" })), "Flere bygg på samme sted"));
  return { node: el("div", { class: "fk-whole" }, el("div", {}, map.box, map.tools, key), choices), show: p => { map.goTo(p.at[0][0], high - p.at[0][1], 1500); map.box.scrollIntoView({ block: "center" }); } };
}

// How much of each road and railway line is in a zone, and how much NVE has looked into, so that a low number is not read as safe.
function netTable(rows, title, about) {
  const own = (rows || []).filter(n => n.metres - n.tunnel > 0);
  if (!own.length) return null;
  const length = (head, value) => ({ head, number: true, value, cell: n => value(n) ? km(value(n)) : "0" });
  return el("section", {}, el("h2", {}, title), el("p", {}, about), dataTable("Kilometer utenom tunneler. En strekning kan ligge i flere soner.", [{ head: "Strekning", value: n => n.name }, { head: "Type", value: n => NETS[n.kind] }, length("I sone", n => n.any), length("Flom", n => n.flood), length("Skred", n => n.slide), length("Kvikkleire", n => n.clay),
    length("Kartlagt for flom", n => n.flood_mapped), length("I alt", n => n.metres - n.tunnel)], own, { id: "farekart-vei", label: "Finn en strekning", hint: "For eksempel E6 eller Dovrebanen", sort: 2, down: true }));
}

// ---- one kommune ----------------------------------------------------------------------------------------------
const roadsAndRail = (rows, key = "any") => { const inside = lengths(rows, key); return Object.keys(NETS).filter(kind => inside[kind]).map(kind => km(inside[kind]) + " km " + (kind === "rail" ? "jernbane" : "europavei og riksvei")); };
function readySummary(k) {
  if (!k.network) return null;   // a file from before the infrastructure was read
  const t = k.tally, inside = [...some(t, "in_any", READY), ...roadsAndRail(k.network)], look = ready(t, "look_into"), all = ready(t, "all");
  return el("p", {}, el("strong", {}, "Viktig infrastruktur: "), inside.length ? words(inside) + " ligger i en kartlagt faresone. " : "Vi fant ikke noe i en kartlagt faresone" + (all ? " blant " + words(some(t, "all", READY)) : "") + ". ", look ? number(look) + (inside.length ? " steder til" : " av stedene") + " bør noen se nærmere på. " : "");
}
function kommuneSummary(k) {
  const care = k.places.filter(p => CARE.includes(p.kind));
  const t = k.tally, hits = Object.keys(HAZARDS).filter(h => care.some(p => p.hazards[h].state === "in")), inside = both(t, "in_any"), blank = care.filter(p => unmapped(p).length).length, look = both(t, "look_into"), all = both(t, "all");
  if (!all) return [el("p", { class: "lead" }, "Vi har ikke fått plassert noen skoler eller sykehjem i " + k.name + " på kartet."), readySummary(k)];
  const parts = ["school", "nursing_home"].filter(kind => t[kind].in_any).map(kind => several(t[kind].in_any, kind));
  return [el("p", { class: "lead" }, inside ? words(parts) + " i " + k.name + " ligger i en faresone for " + words(hits.map(h => HAZARDS[h].toLowerCase())) + "." : "Ingen av skolene eller sykehjemmene i " + k.name + " ligger i en sone som er kartlagt nøye."),
    surgeGap(k) ? el("p", {}, el("strong", {}, surgeGap(k)), " Vi vet derfor ikke om stedene i " + k.name + " kan nås av stormflo.") : null,
    el("p", {}, t.school.pupils_in ? "Skolene i sone har til sammen minst " + number(t.school.pupils_in) + " elever. " : "", look ? number(look) + (inside ? " til" : "") + " bør noen se nærmere på. " : "",
      both(t, "not_surveyed") ? "For " + number(both(t, "not_surveyed")) + " av " + number(all) + " sier et grovt kart at det kan være fare, men ingen har kartlagt stedet nøye. " : "",
      blank ? (blank === all ? (all === 1 ? "Stedet" : "Ingen av stedene") + (all === 1 ? " er ikke" : " er") : number(blank) + " av " + number(all) + " er ikke") + " kartlagt nøye for både flom og skred, så vi vet ikke om " + (blank === 1 ? "det er trygt." : "de er trygge.") : ""),
    readySummary(k),
    el("p", {}, el("strong", {}, "Dette må kommunen ta stilling til: "), [inside ? "Er stedene vurdert, og finnes det en plan for å få alle ut?" : look || blank ? "Skal stedene kartlegges nøyere?" : null,
      k.network && (ready(t, "in_any") || roadsAndRail(k.network).length) ? "Virker beredskapen hvis stedene eller veiene i sonen er rammet?" : null].filter(Boolean).join(" ") || "Er dere enige i det kartene viser?")];
}
const GROUPS = [["I faresone", "Bygget står i en sone for noe et nytt bygg av samme type må tåle."], ["Nær en faresone, eller i sone for noe mer sjeldent", "Her kan små forskjeller i terrenget avgjøre."],
  ["Kan være utsatt, men ikke kartlagt nøye", "Et grovt kart sier at det kan være fare. En nøye kartlegging kan vise at det går bra, eller at det ikke gjør det."], ["Vi fant ingen fare på kartene", "Det betyr ikke at stedet er trygt. Se på hvert sted om det er kartlagt."]];
function placeLine(p, onMap) {
  return openingLine("fk-" + p.id, p.name, KINDS[p.kind][2] + (p.pupils ? ", " + number(p.pupils) + " elever" : ""), [tags(p).length ? el("div", { class: "fk-tags" }, tags(p)) : el("span", { class: "soft" }, unmapped(p).length ? "Ikke kartlagt nøye for " + words(unmapped(p)) : "Kartlagt for flom og skred, utenfor sonene")], () => el("div", {},
    el("ul", { class: "list" }, Object.entries(HAZARDS).map(([h, name]) => el("li", {}, el("strong", {}, name + ": "), said(h, p.hazards[h], p.kind), p.hazards[h].url ? [" ", outside(p.hazards[h].url, "Les NVEs rapport om stedet")] : null))),
    el("p", { class: "soft" }, p.kind === "airport" && p.from_building ? "Sett fra midten av rullebanen og " + (p.at.length === 2 ? "ett bygg" : number(p.at.length - 1) + " bygg") + " ved flyplassen." : p.from_building ? "Sett fra " + (p.at.length === 1 ? "ett bygg" : number(p.at.length) + " bygg") + " i Matrikkelen." : p.kind === "town_hall" ? "Sett fra adressen kommunen er registrert på. Kriseledelsen kan holde til et annet sted."
      : p.kind === "fire_station" ? "Sett fra punktet DSB har for stasjonen." : p.kind === "airport" ? "Sett fra midten av rullebanen." : "Vi fant ikke bygget i Matrikkelen og brukte adressen. Plasseringen er derfor mindre sikker.", p.others ? " " + number(p.others) + (p.others === 1 ? " enhet til" : " enheter til") + " er registrert på samme adresse." : ""),
    el("p", {}, el("button", { type: "button", onclick: () => onMap(p) }, "Vis på kartet"))));
}
async function one(code) {
  const movedOn = pageWatch();
  const [k, texts, build] = await Promise.all([data("farekart/" + enc(code) + ".json"), api("/hazard-texts").catch(notThere), api("/build")]);
  if (movedOn()) return;
  if (!k) return all("Vi fant ikke noe farekart for kommune " + code + ". Velg kommunen i listen.");
  visit("Farekart: " + k.name);
  const order = p => inZone(p) ? 0 : !lookInto(p) ? 3 : states(p).some(s => s === "near" || s === "beyond") ? 1 : 2, rows = [...k.places].sort((a, b) => a.name.localeCompare(b.name, "nb"));
  const lines = new Map(), table = some => openingTable(["Sted", "Hva kartene viser"], some.map(p => { const made = placeLine(p, chosen => map.show(chosen)); lines.set(p.id, made[0]); return made; }));
  const map = kommuneMap(k, p => { const at = lines.get(p.id), fold = at.closest("details"), press = at.querySelector(".openline"); if (fold) fold.open = true; if (press.getAttribute("aria-expanded") !== "true") press.click(); at.scrollIntoView({ block: "center" }); press.focus({ preventScroll: true }); });
  show(trailBar(), el("p", { class: "overline" }, link("farekart", "Farekart")), el("h1", { class: "small" }, (k.network ? "Skoler, sykehjem og viktig infrastruktur i faresoner: " : "Skoler og sykehjem i faresoner: ") + k.name), sourceLine(k),
    kommuneSummary(k), twoTraps(),
    el("section", { class: "not-in-note" }, el("h2", {}, "Kartet"), map.node),
    rows.length ? el("section", { class: "fk-list" }, el("h2", {}, "Sted for sted"), el("p", {}, "Trykk på et navn for å se hva hvert kart sier."), GROUPS.map(([name, about], i) => { const own = rows.filter(p => order(p) === i);
      return own.length ? el("details", { class: "more", open: !i || own.length <= 8 && i < 3 ? "" : null }, el("summary", {}, name + " (" + number(own.length) + ")"), el("p", { class: "soft" }, about), table(own)) : null; })) : null,
    netTable(k.network, "Vei og jernbane i faresoner", "Bare det som ligger i " + k.name + ". Mye av veien og banen er ikke kartlagt nøye, så tallene er et minstemål."),
    k.lost.length ? el("section", {}, el("h2", {}, "Mangler på kartet"), el("p", {}, "Disse står i registrene, men vi fant ikke adressen. Vi vet derfor ikke om de ligger i en faresone."), el("ul", {}, k.lost.map(p => el("li", {}, p.name + " (" + KINDS[p.kind][0] + ")")))) : null,
    aiPart(texts), yardstick(), el("p", {}, link("kommune/" + enc(k.code), "Gå til siden om " + k.name), " · ", link("farekart", "Se hele landet")), sourceList(k));
  foot(build, texts, sourcesAsProvenance(k));
}

// ---- the country ----------------------------------------------------------------------------------------------
function countryMap(country) {
  const all = country.outline, xs = [], ys = [];
  for (const r of all) { let x = r[0], y = r[1]; xs.push(x); ys.push(y); for (let i = 2; i < r.length; i += 2) { x += r[i]; y += r[i + 1]; xs.push(x); ys.push(y); } }
  const least = (a, b) => Math.min(a, b), most = (a, b) => Math.max(a, b), left = xs.reduce(least), low = ys.reduce(least), high = ys.reduce(most), wide = xs.reduce(most) - left, tall = high - low;
  const names = new Map(country.kommuner.map(k => [k.code, k.name]));
  const dots = country.in_zone.map(([x, y, kind, code, hazards]) => { const m = mark(kind, "in"); m.at = [x - left, high - y]; m.hazards = hazards; m.append(svg("title", {}, KINDS[kind][2] + " i " + names.get(code) + ": " + words(hazards.map(h => HAZARDS[h].toLowerCase()))));
    m.addEventListener("click", () => { location.hash = "farekart/" + enc(code); }); return m; });
  const nets = svg("g", {}, (country.exposed || []).map(([hazard, r]) => { const g = svg("g", {}, exposed([[hazard, r]], n => line([n[0] - left, n[1] - low, ...n.slice(2)], tall))); g.hazards = [hazard]; return g; }));
  const picture = svg("svg", { role: "img", "aria-label": "Kart over Norge med skoler, sykehjem og viktig infrastruktur i faresoner. Antallet for hver kommune står i tabellen under." },
    svg("path", { d: all.map(r => line([r[0] - left, r[1] - low, ...r.slice(2)], tall, true)).join(""), class: "fk-country" }), nets, svg("g", {}, dots));
  const map = movable(picture, [0, 0, wide, tall], "kartet over landet", metres => { for (const m of dots) m.setAttribute("transform", `translate(${m.at[0]} ${m.at[1]}) scale(${metres * Math.max(.45, Math.min(1, 700 / metres))})`); });
  map.box.classList.add("fk-tall");
  const choices = el("fieldset", { class: "fk-choices fk-only" }, el("legend", {}, "Vis steder i sone for"), Object.entries(HAZARDS).map(([h, name]) => el("label", {}, el("input", { type: "checkbox", checked: "", value: h }), el("span", {}, name))));
  choices.addEventListener("change", () => { const on = [...choices.querySelectorAll("input:checked")].map(i => i.value); for (const m of [...dots, ...nets.children]) m.style.display = m.hazards.some(h => on.includes(h)) ? "" : "none"; });
  return el("div", { class: "not-in-note" }, choices, map.box, map.tools, el("ul", { class: "fk-key" }, markKey("school", "in", "Skole i sone"), markKey("nursing_home", "in", "Sykehjem i sone"), country.network ? [markKey("hospital", "in", "Sykehus, brannstasjon, politi, rådhus eller flyplass i sone"), lineKey(["fk-hit", "fk-hit fk-in fk-flood"], "Vei eller bane i flomsone"), lineKey(["fk-hit", "fk-hit fk-in fk-slide"], "Vei eller bane i skredsone"), lineKey(["fk-hit", "fk-hit fk-in fk-clay"], "Vei eller bane i kvikkleiresone")] : null), el("p", { class: "soft" }, "Trykk på et merke for å åpne kartet over kommunen."));
}
function chooser(country, says) {
  const mine = mineKommune(), field = el("input", { type: "text", id: "fk-kommune", list: "fk-navn", autocomplete: "off", placeholder: "Skriv navnet" }), answer = el("p", { class: "soft", role: "status" }, says || "");
  const form = el("form", { class: "kommunevalg" }, el("label", { for: "fk-kommune" }, "Velg kommune"), field, el("datalist", { id: "fk-navn" }, [...country.kommuner].sort((a, b) => a.name.localeCompare(b.name, "nb")).map(k => el("option", { value: k.name }))), el("button", { type: "submit", class: "primary" }, "Vis kartet"),
    mine && country.kommuner.some(k => k.code === mine.code) ? link("farekart/" + enc(mine.code), "Kartet over " + mine.name) : null, answer);
  form.addEventListener("submit", event => { event.preventDefault(); const k = kommuneNamed(country.kommuner, field.value); if (k) location.hash = "farekart/" + enc(k.code); else answer.textContent = "Fant ikke én kommune med det navnet. Velg et navn fra listen."; });
  return form;
}
// DSB's list, function by function: how much of what is on the map is in a zone. What is kept back or missing stands in the same table.
const POWER_LAW = ["section:1990-06-29-50:kapittel-10-paragraf-3", "Enhver plikter å hindre at andre enn rettmessige brukere får adgang eller kjennskap til sensitiv informasjon om kraftforsyningen."];
function criticalTable(country, law) {
  if (!country.network) return null;
  const t = country.tally, inside = lengths(country.network, "any"), whole = lengths(country.network, "metres"), looked = lengths(country.network, "flood_mapped"), p = country.power;
  const cells = parts => parts.map((part, i) => el("div", {}, part));
  const row = ([name, what, why]) => el("tr", {}, el("th", { scope: "row" }, name), what === null ? el("td", { colspan: 2, class: "soft" }, why)
    : what === "power" ? [el("td", {}, number(p.in_any) + " av " + number(p.all) + " transformatorstasjoner"), el("td", { class: "soft" }, "Vi sier ikke hvilke eller hvor. ", law ? [link("section/" + enc(POWER_LAW[0]), "Energiloven § 9-3"), " sier: «" + POWER_LAW[1] + "»"] : "Grunnen er energiloven § 9-3.")]
    : [el("td", {}, cells(what.map(k => k in NETS ? km(inside[k]) + " av " + km(whole[k]) + " km " + NETS[k].toLowerCase() : number(t[k].in_any) + " av " + several(t[k].all, k)))), el("td", {}, cells(what.map(k => k in NETS ? "Bare " + km(looked[k]) + " km " + (k === "rail" ? "jernbane" : "vei") + " er kartlagt for flom" : t[k].not_surveyed ? number(t[k].not_surveyed) + (what.length > 1 ? " " + KINDS[k][1] : "") + " kan være utsatt, men er ikke kartlagt nøye" : "–")))]);
  return el("section", {}, el("h2", {}, "Viktig infrastruktur i faresoner"),
    el("p", {}, "Listen er DSBs egen. DSB har pekt ut 14 funksjoner som samfunnet ikke klarer seg uten. ", outside(DSB, "Les DSBs rapport om kritiske funksjoner"), ". Skoler står ikke på listen. Dem har vi med fordi mange barn er der samtidig."),
    el("div", { class: "figures-wrap", tabindex: "0", role: "region", "aria-label": "DSBs 14 funksjoner" }, el("table", { class: "figures fk-critical" }, el("thead", {}, el("tr", {}, ["Funksjon", "I en kartlagt faresone", "Det vi ikke vet, eller ikke viser"].map(h => el("th", { scope: "col" }, h)))), el("tbody", {}, CRITICAL.map(row)))));
}
// DSB's own words, never retold: the page the link opens has each sentence as it stands here (tests/test_hazard_map.py holds that they are shown as quotes).
const REPORTS = [
  ["Stor flom på Østlandet, et tenkt tilfelle", [
    ["Det vil bli store ødeleggelser på vei og jernbane i området, noe som vil ramme både lokaltrafikk og gjennomgangstrafikk. Det antas også at de fleste husstander i området vil miste strømtilførselen for en kortere periode (3–7 dager).", CRISES, 46],
    ["Ødelagte veier hindrer framkommeligheten blant annet for nødetatene, og viktige veier blir stengt i lang tid på grunn av reparasjoner.", CRISES, 45]]],
  ["Kvikkleireskred i by, et tenkt tilfelle", [["Lokalt blir kritisk infrastruktur som strøm, ekom, vann, vei og jernbane helt ødelagt, og det vil ta inntil en måned å gjenopprette de viktigste funksjonene.", CRISES, 62]]],
  ["Ekstremværet Hans i august 2023, som har skjedd", [
    ["Flere veier ble stengt natt til onsdag, blant annet E6 gjennom Gudbrandsdalen og E16 mellom Aurdal og Bjørgo.", HANS, 23],
    ["Jernbanebrua Randklev bru over Gudbrandsdalslågen i Ringebu brøt sammen i kjølvannet av ekstremværet Hans og flommen i Lågen.", HANS, 23]]]];
const national = country => !country.network ? null : el("section", {}, el("h2", {}, "Hva de nasjonale risikoanalysene sier"), el("p", { class: "soft" }, "Dette er DSBs egne ord."),
  REPORTS.map(([name, quotes]) => [el("h3", {}, name), quotes.map(([words, report, page]) => el("blockquote", { class: "quote" }, el("p", {}, "«" + words + "»"), el("p", { class: "soft" }, outside(report + "#page=" + page, (report === HANS ? "DSBs evaluering av Hans" : "DSBs analyser av krisescenarioer 2019") + ", side " + page))))]));

async function all(says) {
  const movedOn = pageWatch();
  const [country, texts, build, law] = await Promise.all([data("farekart.json"), api("/hazard-texts").catch(notThere), api("/build"), quotedRule(POWER_LAW, () => "")]);   // no link and no quote when the section is not there, or says something else now
  if (movedOn()) return;
  visit("Farekart");
  if (!country) {
    show(trailBar(), el("p", { class: "overline" }, "Farekart"), el("h1", { class: "small" }, "Skoler og sykehjem i faresoner"), el("p", { class: "soft sources" }, "Kilde: ", outside("https://temakart.nve.no/", "NVE")), el("p", {}, "Farekartet er ikke med på siden akkurat nå. Det blir laget en gang i uken. Du kan se sonene hos NVE så lenge."), el("p", {}, outside("https://temakart.nve.no/", "Åpne NVEs kart")));
    foot(build); return;
  }
  const t = country.tally, lost = country.without_place.school + country.without_place.nursing_home, sites = both(t, "all");
  const by = Object.keys(HAZARDS).map(h => el("li", {}, el("strong", {}, HAZARDS[h] + ": "), words([...CARE.map(kind => several(t[kind][h].in || 0, kind)), ...(country.network ? READY.filter(kind => t[kind][h].in).map(kind => several(t[kind][h].in, kind)) : []), ...(LINE_HAZARDS.includes(h) ? roadsAndRail(country.network, h) : [])]) + ".", h === "surge" && surgeGap(country) ? " " + surgeGap(country) + " Tallet gjelder resten av landet." : null));
  show(trailBar(), el("p", { class: "overline" }, "Farekart"), el("h1", { class: "small" }, (country.network ? "Skoler, sykehjem og viktig infrastruktur i faresoner" : "Skoler og sykehjem i faresoner for flom, skred og stormflo")), sourceLine(country),
    el("p", { class: "lead" }, several(t.school.in_any, "school") + " og " + several(t.nursing_home.in_any, "nursing_home") + " i Norge ligger i en faresone." + (t.school.pupils_in ? " Skolene har til sammen minst " + number(t.school.pupils_in) + " elever." : "")),
    surgeGap(country) ? el("p", {}, el("strong", {}, surgeGap(country)), " Der vet vi ikke om stedene ligger i en sone for stormflo.") : null,
    el("p", {}, "For " + number(both(t, "not_surveyed")) + " av " + number(sites) + " skoler og sykehjem sier et grovt kart at det kan være fare, men ingen har kartlagt stedet nøye."),
    country.network ? el("p", {}, el("strong", {}, "Viktig infrastruktur: "), words([...some(t, "in_any", READY), ...roadsAndRail(country.network)]) + " ligger også i en kartlagt faresone.") : null,
    el("p", {}, el("strong", {}, "Dette må hver kommune ta stilling til: "), "Er stedene vurdert, finnes det en plan for å få alle ut, virker beredskapen når veien er stengt, og hva bør kartlegges nøyere?"),
    chooser(country, says), twoTraps(),
    el("section", {}, el("h2", {}, "Hvor de ligger"), el("p", {}, "Et sted kan ligge i flere soner."), el("ul", {}, by), countryMap(country)),
    criticalTable(country, law), national(country),
    aiPart(texts),
    el("section", {}, el("h2", {}, "Kommune for kommune"), dataTable("Antall skoler og sykehjem i hver kommune. Et høyt antall kan også bety at kommunen er stor eller godt kartlagt.", [
      { head: "Kommune", value: k => k.name, cell: k => link("farekart/" + enc(k.code), k.name) }, { head: "Skoler i sone", number: true, value: k => k.tally.school.in_any }, { head: "Sykehjem i sone", number: true, value: k => k.tally.nursing_home.in_any },
      ...(country.network ? [{ head: "Annen beredskap i sone", number: true, value: k => ready(k.tally, "in_any") }, { head: "Km vei og bane i sone", number: true, value: k => k.network_in.rail + k.network_in.road, cell: k => k.network_in.rail + k.network_in.road ? km(k.network_in.rail + k.network_in.road) : "0" }] : []),
      { head: "Flere å se nærmere på", number: true, value: k => both(k.tally, "look_into") }, { head: "Kan være utsatt, ikke kartlagt nøye", number: true, value: k => both(k.tally, "not_surveyed") }, { head: "Skoler og sykehjem i alt", number: true, value: k => both(k.tally, "all") }],
      country.kommuner, { id: "farekart", label: "Finn en kommune", hint: "Skriv navnet", sort: 0 })),
    netTable(country.network, "Jernbane og hovedveier, strekning for strekning", "Mye av veien og banen er ikke kartlagt nøye. Tallene er derfor et minstemål, og de kan ikke brukes til å si hvor det er tryggest."),
    yardstick(), lost ? el("p", { class: "soft" }, number(lost) + (country.network ? " skoler og sykehjem og " + number(READY.reduce((sum, kind) => sum + country.without_place[kind], 0)) + " politistasjoner, rådhus og sykehus" : " skoler og sykehjem") + " er ikke med, fordi vi ikke fant adressen på kartet. De står på siden for kommunen.") : null, sourceList(country));
  foot(build, texts, sourcesAsProvenance(country));
}
const sourcesAsProvenance = c => ({ provenance: c.sources.map(s => ({ attribution: s.publisher + ", " + s.title, licence: s.licence, licence_verified: Boolean(s.licence), reuse_basis: s.licence ? null : "offentleglova/vidarebruk", page: [s.id, s.publisher + ", " + s.title, s.url] })) });
const oneKommune = code => data("farekart/" + code + ".json");
return { open: code => code ? one(code) : all(), one: oneKommune, summary: kommuneSummary };   // the last two for the page of a member of a kommunestyre (status.js)
})();
