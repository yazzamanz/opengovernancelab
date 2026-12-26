// ---- schools and nursing homes in the zones for flood, landslide, quick clay and storm surge (issue #769): the country, and one kommune on a map ----
// The figures and the shapes come from data/farekart.json and data/farekart/<code>.json, made by the connector hazard_map once a week. Two things are
// said wherever a reader can meet them: a place nobody has mapped is not a safe place, and a building in a zone is something to look into, not proof of danger.
// A program has held the registers against the maps. Nothing here is measured on the spot, and no kommune is ranked.
const hazardMap = (() => {
const HAZARDS = { flood: "Flom", surge: "Stormflo", slide: "Skred", clay: "Kvikkleire" };
const KINDS = { school: ["skole", "skoler", "Skole"], nursing_home: ["sykehjem", "sykehjem", "Sykehjem"] };
const COARSE_MAPS = { flom: "flom", kvikkleire: "kvikkleireskred", snoskred: "snøskred", steinsprang: "steinsprang", jordskred: "jord- og flomskred" };
const LOOK_INTO = ["near", "coarse", "beyond"];
const LEGEND = [["flood", "Flom", "Flom i elv og innsjø. NVE har regnet ut hvor langt vannet går."], ["surge", "Stormflo", "Høy sjø ved uvær. Tegnet bare der sonen treffer en skole eller et sykehjem."],
  ["slide", "Skred", "Snøskred, steinsprang og jordskred i bratt terreng."], ["clay", "Kvikkleire", "Soner der det kan være kvikkleire som kan rase ut."]];
const RULES = ["https://www.dibk.no/regelverk/byggteknisk-forskrift-tek17/7/7-2", "https://www.dibk.no/regelverk/byggteknisk-forskrift-tek17/7/7-3"];
const SVG = "http://www.w3.org/2000/svg", MOST_ZOOM = 1.2;   // metres to a pixel at the closest: the lines are drawn to about eight metres, so closer would promise too much
const svg = (tag, attrs, ...inside) => { const node = document.createElementNS(SVG, tag); for (const [k, v] of Object.entries(attrs || {})) if (v !== null && v !== undefined) node.setAttribute(k, v); node.append(...inside.flat().filter(Boolean)); return node; };
const states = p => Object.values(p.hazards).map(h => h.state), inZone = p => states(p).includes("in"), lookInto = p => !inZone(p) && states(p).some(s => LOOK_INTO.includes(s));
const several = (n, kind) => number(n) + " " + KINDS[kind][n === 1 ? 0 : 1], both = (t, key) => t.school[key] + t.nursing_home[key];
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
function said(hazard, h, kind) {
  const name = HAZARDS[hazard].toLowerCase(), asked = hazard === "clay" ? "" : " Det er mer sjeldent enn det nye " + (kind === "school" ? "skoler" : "sykehjem") + " må tåle.";
  if (h.state === "in") return [hazard === "clay" ? "Ligger i en kvikkleiresone. " + level(hazard, h) + "." : "Ligger i en sone " + level(hazard, h) + ".", h.points > 1 ? " Det gjelder " + number(h.points) + " av byggene." : ""];
  if (h.state === "beyond") return ["Ligger i en sone " + level(hazard, h) + "." + asked];
  if (h.state === "near") return ["Ligger utenfor, men bare " + number(h.metres) + " meter fra en sone. Vi måler fra ett punkt i bygget, så en vegg kan stå nærmere."];
  if (h.state === "coarse") return ["Stedet er ikke kartlagt nøye. NVEs grove kart sier at det kan være fare for " + words(h.maps.map(m => COARSE_MAPS[m])) + ". Noen bør se nærmere på det."];
  if (h.state === "open") return [hazard === "clay" ? "Ikke i en kjent sone. Det kan likevel være kvikkleire her, for NVE har ikke funnet alt." : "Ingen har kartlagt faren for " + name + " nøye her. NVEs grove kart viser ingen fare. Det betyr ikke at stedet er trygt."];
  if (h.state === "unknown") return ["Ikke kartlagt nøye, og vi fikk ikke svar fra NVEs grove kart. Vi vet altså ikke."];
  return [hazard === "surge" ? "Utenfor sonene Kartverket har regnet ut for hele kysten." : hazard === "clay" ? "NVE har sett på stedet og ikke funnet fare for et stort kvikkleireskred." : "Kartlagt, og utenfor sonene for det nye " + (kind === "school" ? "skoler" : "sykehjem") + " må tåle."];
}
// Which of flood and landslide nobody has looked into in full at this place. Storm surge is worked out for the whole coast, and quick clay can be anywhere.
const unmapped = p => ["flood", "slide"].filter(h => ["open", "coarse", "unknown"].includes(p.hazards[h].state)).map(h => HAZARDS[h].toLowerCase());
const tags = p => Object.entries(HAZARDS).filter(([k]) => ["in", ...LOOK_INTO].includes(p.hazards[k].state)).map(([k, name]) => el("span", { class: "tag " + (p.hazards[k].state === "in" ? "strong" : "") }, el("span", { class: "fk-swatch fk-" + k, "aria-hidden": "true" }), name + ": " + SHORT[p.hazards[k].state]));

const twoTraps = () => el("div", { class: "fk-traps" },
  el("p", {}, el("strong", {}, "«Ikke kartlagt» betyr ikke trygt."), " Store deler av landet er ikke kartlagt nøye. Mangler det en sone på kartet, kan det være fordi ingen har sett etter."),
  el("p", {}, el("strong", {}, "«I sone» er ikke et bevis på fare."), " Det er et sted noen bør se nærmere på. Bygget kan være sikret eller ligge høyt nok uten at kartet viser det."));

const sourceList = country => el("section", { id: "fk-kilder" }, el("h2", {}, "Kildene"),
  el("ul", { class: "list" }, country.sources.map(s => el("li", {}, outside(s.url, s.publisher + ": " + s.title)))),
  el("p", { class: "soft" }, "Kart og registre er hentet " + day(country.read_on) + ". Et program har sammenlignet dem. Ingen har vært på stedet, og kommunen kan vite mer enn kartene viser."));

// Under the heading: one link for each publisher. Every map and register stands with its own link last on the page.
const sourceLine = c => { const first = new Map(); for (const s of c.sources) if (!first.has(s.publisher)) first.set(s.publisher, s.url);
  return el("p", { class: "soft sources" }, "Kilder: ", [...first].map(([name, url], i) => [i ? " · " : "", outside(url, name)]), ". Hentet " + day(c.read_on) + "."); };
const yardstick = () => el("details", { class: "more" }, el("summary", {}, "Slik har vi gjort det"),
  el("p", {}, "Vi bruker kravene til nye bygg som målestokk. En ny skole skal stå trygt for en flom som kommer omtrent én gang på 200 år, og et nytt sykehjem for en som kommer én gang på 1000 år. Begge skal stå trygt for skred som har 1/5000 sannsynlighet hvert år. ",
    outside(RULES[0], "Se kravene til flom og stormflo"), " og ", outside(RULES[1], "kravene til skred"), " hos DiBK. Kravene gjelder ikke for bygg som alt står der."),
  el("p", {}, "Skolene er de som er i drift i Nasjonalt skoleregister, både grunnskoler og videregående. Sykehjemmene er de som er registrert som sykehjem i Enhetsregisteret. Kjøkken, vaskerier og kontorer er registrert på samme måte. Vi har tatt ut dem som har det i navnet, men noen kan være igjen. Barnehager og omsorgsboliger er ikke med."),
  el("p", {}, "Vi leter etter skolebygg og sykehjem i Matrikkelen innen 300 meter fra adressen, og ser på hvert bygg. Hvert bygg er ett punkt. Finner vi ikke noe bygg, bruker vi adressen, og det står ved stedet."),
  el("p", {}, "Der NVE ikke har kartlagt nøye, spør vi NVEs grove kart. De er laget av en datamaskin ut fra terrenget og viser hvor det kan være fare."));

// ---- AI's part: what to clear up first, and four ways to go, each with something for and against --------------
const claims = rows => el("ul", {}, rows.map(c => el("li", {}, c.text, " ", el("span", { class: "soft" }, "(", c.sections.map((s, i) => [i ? ", " : "", link("section/" + enc(s.section_id), sectionName(s))]), ")"))));
const sectionName = s => docName(s.document_title, s.document_short_title) + " § " + s.section_number;
const WAYS = { plan: "Lag og øv på en plan for å få alle ut", survey: "Få stedet kartlagt nøye", protect: "Sikre bygget eller området", move: "Velg et tryggere sted neste gang dere bygger" };
function aiPart(texts) {
  const { questions, ways } = texts ? texts.data : { questions: [], ways: [] };
  return [questions.length ? kiBlock("proposal", questions[0], { id: "fk-sporsmal", about: "til hva kommunen bør avklare", short: "Avklar først" }, el("h2", { class: "small" }, "Avklar dette først"), claims(questions)) : null,
    ways.length ? kiBlock("proposal", ways[0], { id: "fk-tiltak", about: "til hva kommunen kan gjøre", short: "Mulige tiltak" }, el("h2", { class: "small" }, "Fire ting kommunen kan gjøre"),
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
// A school is round and a nursing home is square. Filled is in a zone, with a dot is to be looked into, and small is neither.
const mark = (kind, state) => svg("g", { class: "fk-mark fk-is-" + state }, svg("circle", { r: 14, class: "fk-press" }), kind === "school" ? svg("circle", { r: state === "other" ? 4 : 7 }) : svg("rect", { x: state === "other" ? -3.5 : -6.5, y: state === "other" ? -3.5 : -6.5, width: state === "other" ? 7 : 13, height: state === "other" ? 7 : 13 }), state === "look" ? svg("circle", { r: 2.4, class: "fk-middle" }) : null);
const markKey = (kind, state, text) => el("li", {}, (() => { const s = svg("svg", { viewBox: "-10 -10 20 20", width: 20, height: 20, "aria-hidden": "true" }, mark(kind, state)); return s; })(), text);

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
  const picture = svg("svg", { role: "img", "aria-label": "Kart over " + k.name + " med faresoner, skoler og sykehjem. Det samme står i listen under kartet." }, hatch.defs, svg("clipPath", { id: "fk-edge" }, svg("rect", { x: 0, y: 0, width: wide, height: high })),
    svg("rect", { x: 0, y: 0, width: wide, height: high, class: "fk-land" }), area(k.base.built, "fk-built"), area(k.base.sea, "fk-water"), area(k.base.lakes, "fk-water"),
    svg("g", { class: "fk-roads", "clip-path": "url(#fk-edge)" }, k.base.roads.F.map(r => svg("path", { d: line(r, high), class: "fk-road" })), k.base.roads.E.map(r => svg("path", { d: line(r, high), class: "fk-road fk-main" }))),
    svg("g", { "clip-path": "url(#fk-edge)" }, layers.mapped, layers.flood, layers.surge, layers.slide, layers.clay), svg("path", { d: shape(k.outline, high), class: "fk-border" }), svg("g", {}, names), svg("g", {}, others), svg("g", {}, marks));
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
  const choices = el("fieldset", { class: "fk-choices" }, el("legend", {}, "Vis på kartet"), LEGEND.map(([name, label, about]) => choose(name, label, about)), choose("mapped", "Kartlagt nøye", "Stiplet linje rundt stedene NVE har kartlagt for flom eller skred. Utenfor linjen vet vi lite."));
  choices.addEventListener("change", event => { layers[event.target.dataset.layer].style.display = event.target.checked ? "" : "none"; });
  const key = el("ul", { class: "fk-key" }, markKey("school", "in", "Skole i sone"), markKey("nursing_home", "in", "Sykehjem i sone"), markKey("school", "look", "Skole å se nærmere på"), markKey("nursing_home", "look", "Sykehjem å se nærmere på"), markKey("school", "other", "Andre skoler"), markKey("nursing_home", "other", "Andre sykehjem"), el("li", {}, svg("svg", { viewBox: "-10 -10 20 20", width: 20, height: 20, "aria-hidden": "true" }, svg("circle", { r: 3, class: "fk-other" })), "Flere bygg på samme sted"));
  return { node: el("div", { class: "fk-whole" }, el("div", {}, map.box, map.tools, key), choices), show: p => { map.goTo(p.at[0][0], high - p.at[0][1], 1500); map.box.scrollIntoView({ block: "center" }); } };
}

// ---- one kommune ----------------------------------------------------------------------------------------------
function kommuneSummary(k) {
  const t = k.tally, hits = Object.keys(HAZARDS).filter(h => k.places.some(p => p.hazards[h].state === "in")), inside = both(t, "in_any"), blank = k.places.filter(p => unmapped(p).length).length, look = both(t, "look_into"), all = both(t, "all");
  if (!all) return [el("p", { class: "lead" }, "Vi har ikke fått plassert noen skoler eller sykehjem i " + k.name + " på kartet.")];
  const parts = ["school", "nursing_home"].filter(kind => t[kind].in_any).map(kind => several(t[kind].in_any, kind));
  return [el("p", { class: "lead" }, inside ? words(parts) + " i " + k.name + " ligger i en faresone for " + words(hits.map(h => HAZARDS[h].toLowerCase())) + "." : "Ingen av skolene eller sykehjemmene i " + k.name + " ligger i en sone som er kartlagt nøye."),
    el("p", {}, t.school.pupils_in ? "Skolene i sone har til sammen minst " + number(t.school.pupils_in) + " elever. " : "", look ? number(look) + (inside ? " til" : "") + " bør noen se nærmere på. " : "",
      both(t, "not_surveyed") ? "For " + number(both(t, "not_surveyed")) + " av " + number(all) + " sier et grovt kart at det kan være fare, men ingen har kartlagt stedet nøye. " : "",
      blank ? (blank === all ? (all === 1 ? "Stedet" : "Ingen av stedene") + (all === 1 ? " er ikke" : " er") : number(blank) + " av " + number(all) + " er ikke") + " kartlagt nøye for både flom og skred, så vi vet ikke om " + (blank === 1 ? "det er trygt." : "de er trygge.") : ""),
    el("p", {}, el("strong", {}, "Dette må kommunen ta stilling til: "), inside ? "Er stedene vurdert, og finnes det en plan for å få alle ut?" : look || blank ? "Skal stedene kartlegges nøyere?" : "Er dere enige i det kartene viser?")];
}
const GROUPS = [["I faresone", "Bygget står i en sone for noe et nytt bygg av samme type må tåle."], ["Nær en faresone, eller i sone for noe mer sjeldent", "Her kan små forskjeller i terrenget avgjøre."],
  ["Kan være utsatt, men ikke kartlagt nøye", "Et grovt kart sier at det kan være fare. En nøye kartlegging kan vise at det går bra, eller at det ikke gjør det."], ["Vi fant ingen fare på kartene", "Det betyr ikke at stedet er trygt. Se på hvert sted om det er kartlagt."]];
function placeLine(p, onMap) {
  return openingLine("fk-" + p.id, p.name, KINDS[p.kind][2] + (p.pupils ? ", " + number(p.pupils) + " elever" : ""), [tags(p).length ? el("div", { class: "fk-tags" }, tags(p)) : el("span", { class: "soft" }, unmapped(p).length ? "Ikke kartlagt nøye for " + words(unmapped(p)) : "Kartlagt for flom og skred, utenfor sonene")], () => el("div", {},
    el("ul", { class: "list" }, Object.entries(HAZARDS).map(([h, name]) => el("li", {}, el("strong", {}, name + ": "), said(h, p.hazards[h], p.kind), p.hazards[h].url ? [" ", outside(p.hazards[h].url, "Les NVEs rapport om stedet")] : null))),
    el("p", { class: "soft" }, p.from_building ? "Sett fra " + (p.at.length === 1 ? "ett bygg" : number(p.at.length) + " bygg") + " i Matrikkelen." : "Vi fant ikke bygget i Matrikkelen og brukte adressen. Plasseringen er derfor mindre sikker.", p.others ? " " + number(p.others) + (p.others === 1 ? " enhet til" : " enheter til") + " er registrert på samme adresse." : ""),
    el("p", {}, el("button", { type: "button", onclick: () => onMap(p) }, "Vis på kartet"))));
}
async function one(code) {
  const [k, texts, build] = await Promise.all([data("farekart/" + enc(code) + ".json"), api("/hazard-texts").catch(notThere), api("/build")]);
  if (!k) return all("Vi fant ikke noe farekart for kommune " + code + ". Velg kommunen i listen.");
  visit("Farekart: " + k.name);
  const order = p => inZone(p) ? 0 : !lookInto(p) ? 3 : states(p).some(s => s === "near" || s === "beyond") ? 1 : 2, rows = [...k.places].sort((a, b) => a.name.localeCompare(b.name, "nb"));
  const lines = new Map(), table = some => openingTable(["Sted", "Hva kartene viser"], some.map(p => { const made = placeLine(p, chosen => map.show(chosen)); lines.set(p.id, made[0]); return made; }));
  const map = kommuneMap(k, p => { const at = lines.get(p.id), fold = at.closest("details"), press = at.querySelector(".openline"); if (fold) fold.open = true; if (press.getAttribute("aria-expanded") !== "true") press.click(); at.scrollIntoView({ block: "center" }); press.focus({ preventScroll: true }); });
  show(trailBar(), el("p", { class: "overline" }, link("farekart", "Farekart")), el("h1", { class: "small" }, "Skoler og sykehjem i faresoner: " + k.name), sourceLine(k),
    kommuneSummary(k), twoTraps(),
    el("section", {}, el("h2", {}, "Kartet"), map.node),
    rows.length ? el("section", { class: "fk-list" }, el("h2", {}, "Sted for sted"), el("p", {}, "Trykk på et navn for å se hva hvert kart sier."), GROUPS.map(([name, about], i) => { const own = rows.filter(p => order(p) === i);
      return own.length ? el("details", { class: "more", open: !i || own.length <= 8 && i < 3 ? "" : null }, el("summary", {}, name + " (" + number(own.length) + ")"), el("p", { class: "soft" }, about), table(own)) : null; })) : null,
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
  const picture = svg("svg", { role: "img", "aria-label": "Kart over Norge med skoler og sykehjem i faresoner. Antallet for hver kommune står i tabellen under." },
    svg("path", { d: all.map(r => line([r[0] - left, r[1] - low, ...r.slice(2)], tall, true)).join(""), class: "fk-country" }), svg("g", {}, dots));
  const map = movable(picture, [0, 0, wide, tall], "kartet over landet", metres => { for (const m of dots) m.setAttribute("transform", `translate(${m.at[0]} ${m.at[1]}) scale(${metres * Math.max(.45, Math.min(1, 700 / metres))})`); });
  map.box.classList.add("fk-tall");
  const choices = el("fieldset", { class: "fk-choices fk-only" }, el("legend", {}, "Vis steder i sone for"), Object.entries(HAZARDS).map(([h, name]) => el("label", {}, el("input", { type: "checkbox", checked: "", value: h }), el("span", {}, name))));
  choices.addEventListener("change", () => { const on = [...choices.querySelectorAll("input:checked")].map(i => i.value); for (const m of dots) m.style.display = m.hazards.some(h => on.includes(h)) ? "" : "none"; });
  return el("div", {}, choices, map.box, map.tools, el("ul", { class: "fk-key" }, markKey("school", "in", "Skole i sone"), markKey("nursing_home", "in", "Sykehjem i sone")), el("p", { class: "soft" }, "Trykk på et merke for å åpne kartet over kommunen."));
}
function chooser(country, says) {
  const mine = mineKommune(), field = el("input", { type: "text", id: "fk-kommune", list: "fk-navn", autocomplete: "off", placeholder: "Skriv navnet" }), answer = el("p", { class: "soft", role: "status" }, says || "");
  const form = el("form", { class: "kommunevalg" }, el("label", { for: "fk-kommune" }, "Velg kommune"), field, el("datalist", { id: "fk-navn" }, [...country.kommuner].sort((a, b) => a.name.localeCompare(b.name, "nb")).map(k => el("option", { value: k.name }))), el("button", { type: "submit", class: "primary" }, "Vis kartet"),
    mine && country.kommuner.some(k => k.code === mine.code) ? link("farekart/" + enc(mine.code), "Kartet over " + mine.name) : null, answer);
  form.addEventListener("submit", event => { event.preventDefault(); const k = kommuneNamed(country.kommuner, field.value); if (k) location.hash = "farekart/" + enc(k.code); else answer.textContent = "Fant ikke én kommune med det navnet. Velg et navn fra listen."; });
  return form;
}
async function all(says) {
  const [country, texts, build] = await Promise.all([data("farekart.json"), api("/hazard-texts").catch(notThere), api("/build")]);
  visit("Farekart");
  if (!country) {
    show(trailBar(), el("p", { class: "overline" }, "Farekart"), el("h1", { class: "small" }, "Skoler og sykehjem i faresoner"), el("p", { class: "soft sources" }, "Kilde: ", outside("https://temakart.nve.no/", "NVE")), el("p", {}, "Farekartet er ikke med på siden akkurat nå. Det blir laget en gang i uken. Du kan se sonene hos NVE så lenge."), el("p", {}, outside("https://temakart.nve.no/", "Åpne NVEs kart")));
    foot(build); return;
  }
  const t = country.tally, lost = country.without_place.school + country.without_place.nursing_home, sites = both(t, "all");
  const by = Object.keys(HAZARDS).map(h => el("li", {}, el("strong", {}, HAZARDS[h] + ": "), several(t.school[h].in || 0, "school") + " og " + several(t.nursing_home[h].in || 0, "nursing_home")));
  show(trailBar(), el("p", { class: "overline" }, "Farekart"), el("h1", { class: "small" }, "Skoler og sykehjem i faresoner for flom, skred og stormflo"), sourceLine(country),
    el("p", { class: "lead" }, several(t.school.in_any, "school") + " og " + several(t.nursing_home.in_any, "nursing_home") + " i Norge ligger i en faresone." + (t.school.pupils_in ? " Skolene har til sammen minst " + number(t.school.pupils_in) + " elever." : "")),
    el("p", {}, "For " + number(both(t, "not_surveyed")) + " av " + number(sites) + " skoler og sykehjem sier et grovt kart at det kan være fare, men ingen har kartlagt stedet nøye."),
    el("p", {}, el("strong", {}, "Dette må hver kommune ta stilling til: "), "Er stedene vurdert, finnes det en plan for å få alle ut, og hva bør kartlegges nøyere?"),
    chooser(country, says), twoTraps(),
    el("section", {}, el("h2", {}, "Hvor de ligger"), el("p", {}, "Et sted kan ligge i flere soner."), el("ul", {}, by), countryMap(country)),
    aiPart(texts),
    el("section", {}, el("h2", {}, "Kommune for kommune"), dataTable("Antall skoler og sykehjem i hver kommune. Et høyt antall kan også bety at kommunen er stor eller godt kartlagt.", [
      { head: "Kommune", value: k => k.name, cell: k => link("farekart/" + enc(k.code), k.name) }, { head: "Skoler i sone", number: true, value: k => k.tally.school.in_any }, { head: "Sykehjem i sone", number: true, value: k => k.tally.nursing_home.in_any },
      { head: "Flere å se nærmere på", number: true, value: k => both(k.tally, "look_into") }, { head: "Kan være utsatt, ikke kartlagt nøye", number: true, value: k => both(k.tally, "not_surveyed") }, { head: "Skoler og sykehjem i alt", number: true, value: k => both(k.tally, "all") }],
      country.kommuner, { id: "farekart", label: "Finn en kommune", hint: "Skriv navnet", sort: 0 })),
    yardstick(), lost ? el("p", { class: "soft" }, number(lost) + " skoler og sykehjem er ikke med, fordi vi ikke fant adressen på kartet. De står på siden for kommunen.") : null, sourceList(country));
  foot(build, texts, sourcesAsProvenance(country));
}
const sourcesAsProvenance = c => ({ provenance: c.sources.map(s => ({ attribution: s.publisher + ", " + s.title, licence: s.licence, licence_verified: Boolean(s.licence), reuse_basis: s.licence ? null : "offentleglova/vidarebruk", page: [s.id, s.publisher + ", " + s.title, s.url] })) });
const oneKommune = code => data("farekart/" + code + ".json");
return { open: code => code ? one(code) : all(), one: oneKommune, summary: kommuneSummary };   // the last two for the page of a member of a kommunestyre (status.js)
})();
