/* ---- "Landet": how it goes with the country and where it is heading, for anyone (the owner, 31 December 2026). SSB's figures for the whole country (landet.json), each with its line year by year
   and SSB's own projection where there is one. The reader starts with a question; the page answers it with figures, says which way each has gone, and shows AI's reading and AI's proposals in places of
   their own. Which way is the better one is AI's choice, stands in LANDF, and is said on the page; where people would disagree, it says nothing. ---- */
Object.assign(ICO, { land: '<path d="M12 3c-3 0-5.500 2.300-5.500 5.400C6.500 12.500 12 19 12 19s5.500-6.500 5.500-10.600C17.500 5.300 15 3 12 3z"/><circle cx="12" cy="8.500" r="2"/><path d="M5 21h14"/>' });
const LAND = "landet",
  /* by figure: 1 where more is better, -1 where less is, 0 where it depends on whom one asks or where the figure is in kroner of the day and rises with the prices;
     what it means for people; and why that way is the better one, so that a reader can disagree */
  LANDF = {
    innbyggere: [0, "Flere folk gir flere hender, og flere som trenger skole, bolig og helsehjelp.", "Det kommer an på: Flere folk gir flere hender, men også flere som trenger hjelp."],
    sysselsatte: [1, "De som jobber, lager det vi lever av og betaler mesteparten av skatten.", "Flere er bedre, fordi det da er flere som deler på jobben og betaler skatt."],
    "offentlig-formue": [0, "Det vi har spart, kan betale for tjenester senere. Men penger kan ikke pleie noen. Det må folk gjøre.", "Det kommer an på: Mer oppspart gir trygghet, men pengene kunne også vært brukt nå. Tallet stiger dessuten med prisene."],
    "offentlige-utgifter": [0, "Dette er alt fra pensjon og sykehus til veier og skoler. Prisene stiger også, så mer penger er ikke alltid mer hjelp.", "Det kommer an på: Mer penger kan gi bedre tjenester, eller bare bety at alt er blitt dyrere."],
    "kraft-laget": [0, "Vann og vind avgjør mye. Derfor svinger tallet fra år til år.", "Det kommer an på: Mer strøm gir rom for mer industri, men kan kreve mer natur."],
    "kraft-brukt": [0, "Strøm som erstatter olje og gass, er bra for klimaet, men da må det lages mer av den.", "Det kommer an på: Mer strøm kan erstatte olje og gass, men kan også være sløsing."],
    strompris: [0, "Dette er det en vanlig husholdning betaler for hver kilowattime, med nettleie og avgifter. Prisstigningen ellers er ikke trukket fra.", "Det kommer an på: Lav pris er bra for den som betaler, men gir mindre grunn til å spare. Prisene ellers stiger også."],
    korn: [1, "Kornet er noe av det vi har å leve av hvis grensene stenger. Dårlig vær kan halvere avlingen.", "Mer er bedre, fordi vi da klarer oss lenger med egen mat."],
    jordbruksareal: [1, "Jord som er bygd ned, får vi ikke tilbake.", "Mer er bedre, fordi vi trenger jorden for å lage mat."],
    boliger: [0, "Det sier hvor mange boliger som finnes, ikke om de ligger der folk vil bo.", "Det kommer an på: Flere boliger hjelper bare der folk mangler et sted å bo."],
    "boliger-fullfoert": [1, "Bygges det lite nå, kan det bli trangt og dyrt om noen år.", "Flere er bedre, fordi det da blir lettere å finne et sted å bo. Ulempen er at det tar plass og natur."],
    trangbodd: [-1, "Trangt betyr færre rom enn det er folk til, og få kvadratmeter til hver.", "Færre er bedre, fordi folk trenger plass til å sove, leke og gjøre lekser."],
    "hoeyere-utdanning": [0, "Mer utdanning gir flere til noen jobber. Vi trenger også folk med fagbrev.", "Det kommer an på: Det avhenger av hvilke fag folk tar, og hva vi mangler."],
    "utdanning-utgifter": [0, "Pengene går til barnehage, skole og studier. Tallet sier ikke hva elevene lærer.", "Det kommer an på: Mer penger kan gi bedre skole, men prisene og lønningene stiger også."],
    klimagasser: [-1, "Dette slippes ut i Norge. Olje og gass som brennes i andre land, er ikke med.", "Lavere er bedre, fordi utslippene varmer opp kloden."],
    "vernet-areal": [1, "Vern stanser det meste av bygging. Det hjelper dyr og planter, men setter også grenser for dem som vil bygge.", "Mer er bedre, fordi dyr og planter trenger steder der de får være i fred."],
    elbiler: [1, "Hver elbil bruker strøm der en annen bil bruker bensin eller diesel.", "Flere er bedre, fordi de ikke slipper ut klimagasser når de kjører."],
    levealder: [1, "Så lenge kan en nyfødt vente å leve, hvis alt blir som i dag.", "Høyere er bedre, fordi flere da får leve et langt liv."],
    "helse-utgifter": [0, "Vi blir eldre, og behandlingen blir bedre og dyrere.", "Det kommer an på: Mer penger kan gi bedre hjelp, eller bety at hjelpen er blitt dyrere."],
    ensomhet: [-1, "Ensomhet går ut over både helsen og livsgleden.", "Lavere er bedre, fordi ensomhet gjør folk syke og triste."],
    "uten-fastlege": [-1, "De har rett til en fast lege, men møter vikarer.", "Færre er bedre, fordi det er tryggere å ha en lege som kjenner deg."],
    "tannlege-udekket": [-1, "Voksne betaler det meste av tannlegen selv.", "Færre er bedre, fordi dårlige tenner blir verre av å vente."],
    lavinntekt: [-1, "Når det varer i flere år, er det vanskelig å klare en uventet regning.", "Færre er bedre, fordi lite penger over tid gjør livet trangere."],
    "lavinntekt-barn": [-1, "Barn kan gå glipp av fritid, ferier og venner når pengene ikke strekker til.", "Færre er bedre, fordi barn ikke kan velge hva familien har å leve av."],
    reallonn: [1, "Over null kan du kjøpe mer for lønnen enn året før. Under null kan du kjøpe mindre.", "Høyere er bedre, fordi lønnen da rekker lenger."],
    priser: [0, "Prisene stiger nesten alltid. Det som betyr noe, er om lønnen og trygden stiger like mye.", "Det kommer an på: Høyere priser er et problem hvis inntekten ikke følger med."],
    boligpris: [0, "Godt for den som eier, tungt for den som skal kjøpe sin første.", "Det kommer an på: Høye priser er bra for den som skal selge, og dårlig for den som skal kjøpe."],
    "formue-topp": [0, "Mye av det er bolig, og aksjer i bedrifter. Hvor likt det bør fordeles, er et politisk spørsmål.", "Det kommer an på: Noen vil ha jevnere fordeling. Andre mener at store formuer gir jobber."],
    "vann-oevelse": [1, "Den som har øvd, finner feilene før det gjelder.", "Flere er bedre, fordi øvelse gjør at vannet kommer raskere tilbake når noe skjer."],
    "vann-avbrudd": [-1, "Gamle rør ryker oftere.", "Færre er bedre, fordi alle trenger vann hele tiden."],
    "vann-lekkasje": [-1, "Vi renser vann som aldri kommer fram til springen.", "Mindre er bedre, fordi det er bortkastet å rense vann som ingen får."],
    "forsvar-utgifter": [0, "Verden er blitt mer urolig. Penger til forsvar kan ikke brukes til noe annet.", "Det kommer an på: Mer til forsvar kan gi trygghet, men blir ikke brukt på annet. Prisene stiger også."],
    vold: [-1, "Det viser hva folk anmelder, ikke alt som skjer.", "Lavere er bedre, fordi ingen skal bli utsatt for vold. Men høyere tall kan også bety at flere tør å anmelde."],
    trafikkdrepte: [-1, "Tallene er små, så ett år kan være tilfeldig. Se på flere år samlet.", "Færre er bedre, fordi hvert tall er et menneske."],
    "tillit-rettsvesen": [1, "Vi følger reglene fordi vi stoler på at de gjelder likt for alle.", "Høyere er bedre, fordi folk da lettere godtar en dom."],
    "tillit-politisk": [1, "Uten tillit er det vanskelig å bli enige om noe som koster nå og hjelper senere.", "Høyere er bedre, fordi det da er lettere å løse noe sammen. Men litt tvil kan også være sunt."],
    valgdeltakelse: [1, "Jo flere som stemmer, jo flere er med på å bestemme.", "Høyere er bedre, fordi flere da er med på å velge hvem som styrer."],
    "bnp-fastland": [1, "Det er dette vi har å dele hvis vi ser bort fra olje og gass.", "Høyere er bedre, fordi vi da har mer å dele. Tallet sier ikke hvem som får, eller hva naturen betaler."],
    neet: [-1, "Mange av dem kommer seg i jobb igjen, men jo lenger det varer, jo vanskeligere blir det.", "Færre er bedre, fordi det er lettere å få jobb senere når man kommer i gang tidlig."],
    sykefravaer: [-1, "Når mange er syke, blir det mer å gjøre for dem som er på jobb.", "Lavere er bedre, fordi færre da er syke. Men det er ikke bra hvis syke går på jobb."],
    eksport: [0, "Det vi selger, betaler for det vi kjøper fra andre. Prisstigningen er ikke trukket fra.", "Det kommer an på: Mer salg gir inntekter, men tallet stiger også når prisene stiger."],
    "eksport-olje": [0, "Prisen på gass og olje bestemmer mye. Uten dem kjøper vi mer enn vi selger.", "Det kommer an på: Salget gir penger til fellesskapet, men oljen og gassen gir utslipp der de brennes."],
    import: [0, "Vi kjøper det andre lager bedre eller billigere. Det gjør oss også avhengige av dem.", "Det kommer an på: Vi får varer vi ikke lager selv, men blir mer avhengige av andre."],
    forskning: [1, "Det tar tid før forskning blir til jobber.", "Mer er bedre, fordi ny kunnskap kan gi nye jobber og bedre løsninger."],
    yrkesaktive: [1, "Jo lavere tallet er, jo færre er det til å jobbe for hver av de eldste.", "Høyere er bedre, fordi det da er flere til å hjelpe hver av de eldste."],
    eldre: [0, "At flere blir gamle, er en seier. Mange av dem vil trenge hjelp i hverdagen.", "Det kommer an på: Det er bra at folk lever lenge, men flere vil trenge hjelp."],
    barn: [0, "Færre barn gir ledige plasser på skolen nå, og færre voksne om tjue år.", "Det kommer an på: Flere barn gir flere voksne senere, men krever barnehager og skoler nå."],
    fruktbarhet: [0, "Hvor mange barn folk får, er deres eget valg. Tallet sier noe om hvor mange vi blir.", "Det kommer an på: Et høyere tall gir flere folk, men dette bestemmer hver enkelt selv."],
  },
  /* by question: which of the four things one wonders about (FASK), the question, the figures in the order they are shown, and what to think about. "bad" and "good" are the figures that went that way. */
  LANDQ = [
    ["na", "Hvordan har folk det?", ["levealder", "ensomhet", "lavinntekt", "lavinntekt-barn", "neet", "sykefravaer", "vold", "trafikkdrepte"], "Hvem har det dårligere enn snittet viser?"],
    ["na", "Er det blitt dyrere å leve?", ["reallonn", "priser", "boligpris", "strompris", "lavinntekt", "trangbodd"], "Hvem merker det mest når både lån, strøm og mat blir dyrere?"],
    ["na", "Hva lever vi av?", ["bnp-fastland", "eksport", "eksport-olje", "import", "sysselsatte", "offentlig-formue", "forskning"], "Hva skal vi selge når vi selger mindre olje og gass?"],
    ["na", "Får folk hjelpen de har rett til?", ["uten-fastlege", "tannlege-udekket", "helse-utgifter", "utdanning-utgifter", "offentlige-utgifter"], "Er det penger eller folk som mangler?"],
    ["fram", "Hvem skal gjøre jobben i 2040?", ["yrkesaktive", "eldre", "barn", "fruktbarhet", "sysselsatte", "neet", "sykefravaer"], "Hva kan gjøres med færre hender, og hva må et menneske gjøre?"],
    ["fram", "Kutter vi utslippene og tar vare på naturen?", ["klimagasser", "elbiler", "kraft-laget", "kraft-brukt", "vernet-areal", "jordbruksareal"], "Hvor skal strømmen komme fra, og hva skal vi la være å bygge ned?"],
    ["fram", "Blir det nok boliger?", ["boliger-fullfoert", "boliger", "innbyggere", "trangbodd", "boligpris"], "Trenger vi flere boliger, eller å bruke dem vi har på en annen måte?"],
    ["prob", "Hva går feil vei?", "bad", "Hvilke av dem henger sammen?"],
    ["prob", "Er vi klare for en krise?", ["vann-oevelse", "vann-avbrudd", "vann-lekkasje", "korn", "jordbruksareal", "kraft-laget", "forsvar-utgifter"], "Hva klarer du deg uten i en uke, og hva må virke?"],
    ["prob", "Stoler vi fortsatt på hverandre?", ["tillit-rettsvesen", "tillit-politisk", "valgdeltakelse", "formue-topp", "ensomhet"], "Hva gjør at folk mister tilliten, og hva gir den tilbake?"],
    ["valg", "Hva kan vi gjøre?", "ways", "Hvem taper på forslaget, og er det verdt det?"],
    ["valg", "Hva har vi fått til?", "good", "Hva gjorde vi riktig, og kan det brukes et annet sted?"],
  ],
  LANDW = { 1: "Siste år", 5: "Siste fem år", 99: "Hele perioden" },
  LSAME = 0.02, // less than two in a hundred is called unchanged
  LWAY = { up: ["Bedre", "check", "guide"], down: ["Dårligere", "warn", "svc"], same: ["Omtrent likt", null, "mute"] },
  isLand = () => A.id === LAND && A.views[S.view][1] === "nasjon";
let LDT = null; // landet.json
const ld = () => {
    const o = (store.land ||= {});
    if (!LANDQ.some((q) => q[1] === o.q)) o.q = LANDQ[0][1];
    if (!LANDW[o.w]) o.w = 5;
    return o;
  },
  lYears = (f) => Object.keys(f.y).filter((y) => !f.ahead.includes(y)).sort(),
  lSaid = (f, v) => v.toLocaleString(LOC, { minimumFractionDigits: f.d, maximumFractionDigits: f.d }).replace("-", "−") + (f.unit ? (f.unit === "%" ? "\u00a0%" : " " + asShown(f.unit)) : ""),
  /* From which year to the newest one: the year itself, or the last before it where not every year has a figure */
  lFrom = (f, w) => {
    const Y = lYears(f),
      to = Y.at(-1),
      L = Y.filter((y) => y < to && +y <= +to - w);
    return Y.length < 2 ? null : [L.at(-1) || (w === 1 ? Y.at(-2) : Y[0]), to];
  },
  /* How much a figure has moved, as a part of where it was. A figure that has been nought or less has no such part, and moves in its own unit. */
  lMove = (f, w = ld().w) => {
    const Y = lFrom(f, w);
    if (!Y) return null;
    const [a, b] = Y.map((y) => f.y[y]),
      pos = Object.values(f.y).every((v) => v > 0),
      part = pos ? b / a - 1 : null;
    return { y0: Y[0], y1: Y[1], a, b, part, same: pos ? Math.abs(part) < LSAME : lSaid(f, a) === lSaid(f, b), up: b > a };
  },
  /* up: the better way, down: the worse one, same, or nothing where it depends on whom one asks */
  lWay = (f, m = lMove(f)) => {
    const d = LANDF[f.id]?.[0];
    return !m || !d ? null : m.same ? "same" : m.up === d > 0 ? "up" : "down";
  },
  lWas = (f, m) => (lSaid(f, m.a) === lSaid(f, m.b) ? "Det samme som i " + m.y0 : (m.up ? "Opp fra " : "Ned fra ") + lSaid(f, m.a) + " i " + m.y0),
  lAhead = (f) => (f.ahead.length ? lSaid(f, f.y[f.ahead.at(-1)]) + " i " + f.ahead.at(-1) : "");
/* The figures of a question. What the reader has let through in the bar on the left, holds here too. */
function lOf(q) {
  const on = new Set(vis.map((r) => r.f.id)),
    all = LDT.f.filter((f) => on.has(f.id)),
    size = (f) => Math.abs(lMove(f)?.part ?? 0);
  if (q[2] === "ways") return [];
  if (typeof q[2] === "string") return all.filter((f) => lWay(f) === (q[2] === "bad" ? "down" : "up")).sort((a, b) => size(b) - size(a));
  return q[2].map((id) => all.find((f) => f.id === id)).filter(Boolean);
}
/* ---- The line of a figure. Solid where it is counted, dashed where SSB projects it. ---- */
function lSvg(L, o) {
  const ns = "http://www.w3.org/2000/svg",
    mk = (t, a, ...k) => {
      const e = document.createElementNS(ns, t);
      for (const [n, v] of Object.entries(a)) if (v != null) e.setAttribute(n, v);
      e.append(...k);
      return e;
    },
    [w, h] = o.big ? [640, 270] : [220, 58],
    P2 = o.big ? { l: 52, r: L.length > 1 ? 16 : 18, t: 20, b: 28 } : { l: 4, r: 6, t: 7, b: 5 },
    V = L.flatMap((s) => s.p.map((p) => p[1])),
    X = L.flatMap((s) => s.p.map((p) => p[0])),
    [x0, x1] = [Math.min(...X), Math.max(...X)];
  let [lo, hi] = [Math.min(...V), Math.max(...V)];
  const T = o.big ? lTicks(lo, hi) : null;
  if (T) [lo, hi] = [Math.min(lo, T[0]), Math.max(hi, T.at(-1))];
  const x = (v) => P2.l + ((v - x0) / (x1 - x0 || 1)) * (w - P2.l - P2.r),
    y = (v) => P2.t + (1 - (v - lo) / (hi - lo || 1)) * (h - P2.t - P2.b),
    s = mk("svg", { viewBox: `0 0 ${w} ${h}`, class: o.big ? "lbig" : "lspark", role: "img", "aria-label": o.label });
  if (T) {
    for (const t of T) s.append(mk("line", { x1: P2.l, x2: w - P2.r, y1: y(t), y2: y(t), class: "lgr" }), mk("text", { x: P2.l - 7, y: y(t) + 4, "text-anchor": "end" }, nf(t, 2).replace("-", "−")));
    const all = [...new Set(X)].sort((a, b) => a - b),
      room = Math.ceil(44 / ((w - P2.l - P2.r) / (x1 - x0 || 1))),
      shown = [];
    for (const v of all.reverse()) if (!shown.length || shown.at(-1) - v >= room) shown.push(v);
    for (const v of shown) s.append(mk("text", { x: x(v), y: h - 8, "text-anchor": "middle" }, String(v)));
  } else if (lo < 0 && hi > 0) s.append(mk("line", { x1: P2.l, x2: w - P2.r, y1: y(0), y2: y(0), class: "lgr" }));
  for (const q of L) {
    const pt = (p) => x(p[0]).toFixed(1) + " " + y(p[1]).toFixed(1),
      now = q.p.filter((p) => !p[2]),
      next = q.p.filter((p) => p[2]);
    s.append(mk("path", { d: "M" + now.map(pt).join("L"), class: "lln", style: `--c:var(--${q.c})` }));
    if (next.length) s.append(mk("path", { d: "M" + [now.at(-1), ...next].map(pt).join("L"), class: "lln ah", style: `--c:var(--${q.c})` }));
    for (const p of o.big ? q.p : [now.at(-1)]) s.append(mk("circle", { cx: x(p[0]), cy: y(p[1]), r: p === now.at(-1) ? 4.5 : 3, class: p[2] ? "ldt ah" : "ldt", style: `--c:var(--${q.c})` }));
  }
  if (o.big) {
    // Every year can be read by pointing anywhere near it
    const line = mk("line", { y1: P2.t, y2: h - P2.b, class: "lcr", visibility: "hidden" }),
      years = [...new Set(X)];
    s.append(line);
    s.addEventListener("pointermove", (e) => {
      const b = s.getBoundingClientRect(),
        at = ((e.clientX - b.left) / b.width) * w,
        v = years.reduce((a, c) => (Math.abs(x(c) - at) < Math.abs(x(a) - at) ? c : a));
      line.setAttribute("x1", x(v));
      line.setAttribute("x2", x(v));
      line.setAttribute("visibility", "visible");
      o.say(v);
    });
    s.addEventListener("pointerleave", () => {
      line.setAttribute("visibility", "hidden");
      o.say(null);
    });
  }
  return s;
}
/* Round numbers up the side, four or five of them */
function lTicks(lo, hi) {
  const span = hi - lo || Math.abs(hi) || 1,
    raw = span / 4,
    ten = 10 ** Math.floor(Math.log10(raw)),
    step = [1, 2, 2.5, 5, 10].map((k) => k * ten).find((k) => k >= raw),
    from = Math.floor(lo / step),
    L = [];
  for (let i = from; ; i++) {
    L.push(+(i * step).toPrecision(10));
    if (i * step >= hi) return L;
  }
}
const lPts = (f, w = (v) => v) => Object.keys(f.y).sort().map((y) => [+y, w(f.y[y]), f.ahead.includes(y)]),
  lTag = (f) => {
    const k = lWay(f),
      [w, sign, c] = LWAY[k] || [];
    return w ? el("span", { class: "ltg " + k, style: "--c:var(--" + c + ")" }, sign ? ico(sign, 14) : null, w) : null;
  };
function lSet(o, focus) {
  Object.assign(ld(), o);
  keep();
  landDraw();
  if (focus) $("desk").querySelector(focus)?.focus({ preventScroll: true });
}
const lCard = (f, now) => {
  const m = lMove(f),
    ah = lAhead(f);
  return el(
    "li",
    {},
    el(
      "button",
      {
        type: "button",
        class: "lcd",
        "data-f": f.id,
        "aria-pressed": f === now,
        onclick: () => {
          lSet({ at: f.id, with: "" }, `[data-f="${f.id}"]`);
          if (innerWidth < 900) $("desk").querySelector(".lop")?.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
        },
      },
      el("span", { class: "lnm" }, asShown(f.name)),
      el("b", {}, lSaid(f, f.y[lYears(f).at(-1)]), el("small", {}, " " + lYears(f).at(-1))),
      lSvg([{ p: lPts(f), c: "law" }], { label: "" }),
      el("span", { class: "lwas" }, m ? lWas(f, m) : "", ah ? el("em", {}, "SSB venter " + ah) : null),
      lTag(f),
    ),
  );
};
/* What the figures say together, counted by the page. Which way is better is AI's choice, and the sentence with the count says so itself. */
const LCHOSE = "KI har valgt hva som er bedre for hvert tall. Etter det valget er ";
function lAnswer(q, F) {
  if (q[2] === "ways") return "KI har lest tallene og skrevet ni mulige grep, med hva de gir og hva de koster. Ingen av dem er valgt.";
  const n = { up: 0, down: 0, same: 0 };
  F.forEach((f) => (n[lWay(f)] !== undefined ? n[lWay(f)]++ : 0));
  const w = ld().w,
    when = w === 1 ? "det siste året" : w === 5 ? "de siste fem årene" : "så langt tilbake tallene går",
    top = F.filter((f) => lWay(f) === "down").sort((a, b) => Math.abs(lMove(b).part || 0) - Math.abs(lMove(a).part || 0))[0];
  if (!F.length) return "Ingen av tallene i utvalget passer her.";
  if (q[2] === "bad") return LCHOSE + nf(F.length) + " av " + nf(vis.length) + " tall blitt dårligere " + when + ". De som har endret seg mest, står først.";
  if (q[2] === "good") return LCHOSE + nf(F.length) + " av " + nf(vis.length) + " tall blitt bedre " + when + ". De som har endret seg mest, står først.";
  const open = F.length - n.up - n.down - n.same,
    L = [["up", " blitt bedre"], ["down", " blitt dårligere"], ["same", " omtrent som før"]].filter(([k]) => n[k]).map(([k, w2], i) => nf(n[k]) + (i ? "" : " av " + nf(F.length) + " tall") + w2);
  if (!L.length) return "Her har KI ikke valgt hva som er bedre, for det kommer an på hvem du spør.";
  return LCHOSE + L.join(", ").replace(/, ([^,]+)$/, " og $1") + " " + when + "." + (open ? " For " + nf(open) + " av dem kommer det an på hvem du spør." : "") + (top ? " Mest å se på: «" + asShown(top.name) + "»." : "");
}
/* One figure, large, with the other one the reader sets beside it. Two figures of different kinds have one axis only when both start at 100. */
function lOpen(f) {
  const T = LDT.t[f.t],
    pos = (x) => Object.values(x.y).every((v) => v > 0),
    can = pos(f) ? LDT.f.filter((x) => x !== f && pos(x) && lBoth(f, x).length > 1) : [],
    g2 = can.find((x) => x.id === ld().with),
    both = g2 ? lBoth(f, g2) : null,
    base = both?.[0],
    said = el("p", { class: "lsay", role: "status" }),
    L = g2
      ? [
          { p: lPts(f, (v) => (v / f.y[base]) * 100).filter((p) => p[0] >= +base), c: "law", f },
          { p: lPts(g2, (v) => (v / g2.y[base]) * 100).filter((p) => p[0] >= +base), c: "svc", f: g2 },
        ]
      : [{ p: lPts(f), c: "law", f }],
    m = lMove(f),
    rest = m ? lWas(f, m) + ". " + (lAhead(f) ? "SSB venter " + lAhead(f) + "." : "") : "",
    talk = (v) => {
      said.replaceChildren(
        ...(v == null
          ? [g2 ? "Begge er satt til 100 i " + base + ", så du ser hvilken som har endret seg mest. At de følger hverandre, betyr ikke at den ene gir den andre." : rest]
          : [el("b", {}, v + ": "), L.map((s) => (s.f.y[v] == null ? null : (L.length > 1 ? asShown(s.f.name) + " " : "") + lSaid(s.f, s.f.y[v]) + (s.f.ahead.includes(String(v)) ? " (SSB venter)" : ""))).filter(Boolean).join(" · ")]),
      );
    },
    laws = LDT.laws.filter((l) => LDT.t[l[0]] === T),
    Y = Object.keys(f.y).sort();
  talk(null);
  return el(
    "article",
    { class: "lop", "aria-label": asShown(f.name) },
    el("header", {}, el("small", {}, asShown(T.name)), el("h3", {}, asShown(f.name)), el("p", { class: "lnow" }, el("b", {}, lSaid(f, m ? m.b : f.y[Y.at(-1)])), " i " + (m ? m.y1 : Y.at(-1)), lTag(f))),
    g2
      ? el(
          "p",
          { class: "lleg" },
          L.map((s) => el("span", {}, el("i", { style: "--c:var(--" + s.c + ")" }), asShown(s.f.name))),
        )
      : null,
    lSvg(L, { big: 1, say: talk, label: L.map((s) => asShown(s.f.name) + ": " + lSaid(s.f, s.f.y[lYears(s.f)[0]]) + " i " + lYears(s.f)[0] + ", " + lSaid(s.f, s.f.y[lYears(s.f).at(-1)]) + " i " + lYears(s.f).at(-1)).join(". ") }),
    said,
    can.length
      ? el(
          "p",
          { class: "lwi" },
          el("label", { for: "lwith" }, "Sett ved siden av"),
          el(
            "select",
            { class: "f", id: "lwith", onchange: (e) => lSet({ with: e.target.value }, "#lwith") },
            el("option", { value: "" }, "Velg et tall"),
            can.map((x) => el("option", { value: x.id, selected: x === g2 ? "" : null }, asShown(x.name))),
          ),
        )
      : null,
    LANDF[f.id] ? el("section", { class: "lwhy" }, el("h4", {}, "Hva er bedre?"), el("p", { class: "lbet" }, LANDF[f.id][2]), el("h4", {}, "Hva betyr det?"), el("p", {}, LANDF[f.id][1]), kib("KI har skrevet hva tallet betyr, og valgt hvilken vei som er bedre. Tallet er SSBs eget.", "31. desember 2026", OPUS, "Tallene kommer fra SSB.")) : null,
    f.note ? el("p", { class: "soft" }, asShown(f.note)) : null,
    T.gap ? el("p", { class: "soft" }, asShown(T.gap)) : null,
    el(
      "details",
      {},
      el("summary", {}, "Alle årene"),
      el(
        "table",
        { class: "ltb" },
        el("tbody", {}, Y.map((y) => el("tr", {}, el("th", { scope: "row" }, y + (f.ahead.includes(y) ? " (SSBs framskriving)" : "")), el("td", {}, lSaid(f, f.y[y]))))),
      ),
    ),
    laws.length
      ? el(
          "details",
          {},
          el("summary", {}, "Lover som styrer dette (" + nf(laws.length) + ")"),
          el("p", { class: "soft" }, "KI har valgt lovene. Listen er ikke hel, og ikke validert."),
          el(
            "ul",
            {},
            laws.map(([, d, at, n, words]) => el("li", {}, wbtn(lawN2(DATA.docs[d][0]) + " § " + n, { t: "law", k: WK(0, DATA.docs[d]), ...(at ? { at } : {}) }), el("q", { lang: "nb" }, words))),
          ),
        )
      : null,
    el("p", { class: "lsrc" }, "Kilde: ", out(f.url, "SSB, tabell " + f.table), f.sum ? " Vi har lagt sammen eller delt SSBs tall." : ""),
  );
}
const lBoth = (a, b) => lYears(a).filter((y) => lYears(b).includes(y));
/* What AI reads out of the figures, for each of the three ways to see the country; with "ways", also what could be done */
const lBrief = (p, ways) =>
  p.brief
    ? el(
        "section",
        { class: "lbr" },
        el("h3", {}, asShown(p.name)),
        el("p", { class: "lhd" }, asShown(p.brief.headline)),
        ways
          ? el(
              "div",
              { class: "lways" },
              p.brief.ways.map((w) =>
                el("div", {}, el("b", {}, asShown(w.what)), el("p", {}, el("span", { class: "lpl" }, "Gir: "), asShown(w.gives)), el("p", {}, el("span", { class: "lmi" }, "Koster: "), asShown(w.costs))),
              ),
            )
          : null,
        el("details", {}, el("summary", {}, "Hvorfor KI peker på dette"), el("ul", {}, p.brief.notice.map((t) => el("li", { lang: "nb" }, t)))),
        el("small", { class: "soft" }, (ways ? "Forslag fra KI. " : "KIs lesning. ") + asShown(p.brief.mark)),
      )
    : null;
function landDraw() {
  const B = $("desk"),
    top = B.scrollTop;
  B.hidden = false;
  $("app").classList.add("notime", "onde", "nodet", "ez");
  $("app").classList.remove("det");
  $("stage").classList.add("dsk", "ez");
  B.setAttribute("aria-label", "Landet");
  deskKey = "";
  const o = ld(),
    q = LANDQ.find((x) => x[1] === o.q),
    F = lOf(q),
    now = F.find((f) => f.id === o.at) || F[0],
    ways = q[2] === "ways",
    P3 = LDT.p.filter((p) => ways || F.some((f) => LDT.t[f.t].p === p.id));
  B.replaceChildren(
    el(
      "div",
      { class: "lw0" },
      el("header", { class: "dkh" }, el("h2", {}, "Hvordan går det med landet?"), el("p", { class: "soft" }, "Velg et spørsmål. Tallene er SSBs, for hele Norge.")),
      el(
        "div",
        { class: "lqs" },
        Object.keys(FASK).map((k) =>
          el(
            "div",
            { role: "group", "aria-label": FASK[k][1] },
            el("b", { title: FASK[k][1] }, FASK[k][0]),
            LANDQ.filter((x) => x[0] === k).map((x) => el("button", { type: "button", class: "chip", "aria-pressed": x === q, "data-q": x[1], onclick: () => lSet({ q: x[1], at: "", with: "" }, `[data-q="${x[1]}"]`) }, x[1])),
          ),
        ),
      ),
      el(
        "div",
        { class: "lan" },
        el("p", {}, el("b", {}, lAnswer(q, F))),
        el("p", { class: "soft" }, "Tenk over: " + q[3]),
        F.some((f) => ["2020", "2021"].includes(lMove(f)?.y0)) ? el("p", { class: "soft" }, "Noen av tallene måles fra 2020 eller 2021. Da var det korona, og mye var uvanlig.") : null,
        ways
          ? null
          : el(
              "div",
              { class: "seg3", role: "group", "aria-label": "Hvor langt tilbake vi måler" },
              Object.entries(LANDW).sort((a, b) => a[0] - b[0]).map(([k, w]) => el("button", { type: "button", "aria-pressed": +k === o.w, "data-w": k, onclick: () => lSet({ w: +k }, `[data-w="${k}"]`) }, w)),
            ),
      ),
      ways ? el("div", { class: "lbs" }, P3.map((p) => lBrief(p, 1))) : null,
      F.length ? el("div", { class: "lgd" }, el("ul", { class: "lcs" }, F.map((f) => lCard(f, now))), el("div", { class: "lrt" }, now ? lOpen(now) : null)) : null,
      !ways && P3.length ? el("div", { class: "lbs" }, el("h3", { class: "lbh" }, "Dette legger KI merke til"), P3.map((p) => lBrief(p, 0))) : null,
    ),
  );
  B.scrollTop = top;
}
/* Analyser: how much the figures have moved, beside each other */
Object.assign(FV, {
  "@lfem": { name: "Endring siste fem år", v: (r) => lPart(r.f, 5), tip: "I prosent av det tallet var. Tall som har vært null eller lavere, er ikke med." },
  "@laar": { name: "Endring siste år", v: (r) => lPart(r.f, 1), tip: "I prosent av det tallet var. Tall som har vært null eller lavere, er ikke med." },
  "@lvei": {
    name: "Bedre eller dårligere",
    ki: 1,
    L: ["Dårligere", "Omtrent likt", "Bedre", "Kommer an på"],
    grey: "Kommer an på",
    v: (r) => LWAY[lWay(r.f, lMove(r.f, 5))]?.[0] || "Kommer an på",
    tip: "Endringen de siste fem årene. KI har valgt hva som er bedre. Ikke validert.",
  },
});
/* The surface: every figure is a row, so the table, the downloads and Analyser work as everywhere else */
function landSurface(D) {
  LDT = D;
  const C = ["law", "guide", "svc"],
    PI = Object.fromEntries(D.p.map((p, i) => [p.id, i])),
    cat = (h, v, more) => ({ h, v, t: "cat", ...more });
  return {
    notime: 1,
    from: YA,
    to: TODAY,
    min: YA,
    max: TODAY,
    id: LAND,
    name: "Landet",
    title: "Hvordan går det med landet?",
    about: "Tall for hele Norge, år for år: hvordan folk har det, hva vi har, hva vi lever av, og hva som kommer.",
    src: "Alle tallene er fra SSB, for hele landet. KI har skrevet hva tallene betyr, valgt hvilken vei som er bedre, og skrevet forslagene. Ikke validert.",
    rows: D.f.map((f) => {
      const Y = lYears(f);
      return { id: "n" + f.id, name: f.name, kind: PI[D.t[f.t].p], f, dep: -1, hits: [], changed: null, size: 1, count: 1, color: C[PI[D.t[f.t].p]], last: f.y[Y.at(-1)], year: Y.at(-1), links: [null, f.url] };
    }),
    kinds: D.p.map((p, i) => [p.short, C[i]]),
    kindLabel: "Hva det handler om",
    kpis: (rows) => [
      [nf(rows.length), "tall om landet i utvalget", null, "law"],
      [nf(rows.filter((r) => lWay(r.f) === "up").length), "er blitt bedre, etter KIs valg av hva som er bedre", null, "guide"],
      [nf(rows.filter((r) => lWay(r.f) === "down").length), "er blitt dårligere, etter det samme valget", null, "svc"],
    ],
    cols: [
      cat("Hva det handler om", (r) => D.p[r.kind].short, { role: "kind" }),
      cat("Tema", (r) => D.t[r.f.t].name, { wd: 180 }),
      { h: "Siste tall", n: 1, t: "num", wd: 150, v: (r) => r.last, f: (r) => lSaid(r.f, r.last) },
      { h: "År", n: 1, t: "num", v: (r) => +r.year, f: (r) => r.year },
      { h: "Siste år", n: 1, t: "num", u: "%", v: (r) => lPart(r.f, 1), f: (r) => lPc(lPart(r.f, 1)), tip: "Hvor mye tallet har endret seg, i prosent av det det var." },
      { h: "Siste fem år", n: 1, t: "num", u: "%", v: (r) => lPart(r.f, 5), f: (r) => lPc(lPart(r.f, 5)), tip: "Hvor mye tallet har endret seg, i prosent av det det var." },
      { h: "SSB venter", t: "text", v: (r) => lAhead(r.f) || "–" },
      { h: "Bedre eller dårligere", t: "cat", ki: 2, wd: 170, v: (r) => LWAY[lWay(r.f, lMove(r.f, 5))]?.[0] || "Kommer an på", tip: "Endringen de siste fem årene. KI har valgt hva som er bedre. Ikke validert." },
      SOURCE,
    ],
    sort: 5,
    views: [["Arbeidsflate", "nasjon", ""]],
    group: (r) => D.t[r.f.t].name,
    facts: (r) => [
      ["Siste tall", lSaid(r.f, r.last) + " i " + r.year],
      ...((m) => (m ? [["Endring", lWas(r.f, m)]] : []))(lMove(r.f, 5)),
      ...(r.f.ahead.length ? [["SSB venter", lAhead(r.f)]] : []),
      ...(LANDF[r.f.id] ? [["Hva som er bedre, valgt av KI", LANDF[r.f.id][2]]] : []),
      ...(r.f.note ? [["Om tallet", r.f.note]] : []),
    ],
    lists: (r) => [["Lover som styrer dette", D.laws.filter((l) => l[0] === r.f.t).map((l) => docRow(l[1])).filter(Boolean)]],
    mark: ["KI har valgt hva som er bedre", "Tallene er SSBs. KI har valgt hvilken vei som er bedre, og hvilke lover som hører til.", "31. desember 2026", OPUS],
    actions: [],
  };
}
const lPart = (f, w) => ((m) => (m?.part == null ? null : m.part * 100))(lMove(f, w)),
  lPc = (v) => (v == null ? "–" : (v > 0 ? "+" : "") + nf(v, 1).replace("-", "−") + " %");
/* The file is fetched when somebody opens the surface, and not before */
async function readyLand() {
  if (LDT) return true;
  try {
    U.push(landSurface(await getF("landet.json")));
    return true;
  } catch (e) {
    console.error(e);
    toast("Tallene kom ikke fram. Prøv igjen om litt.");
    return false;
  }
}
Object.assign(PARTI, { tvillingen: ["Tvillingen", "book"], [LAND]: ["Landet", "land"] });
Object.assign(PART, { tvillingen: "Tvillingen", [LAND]: "Landet nå og framover" });
ANAF[LAND] = {
  one: "tall",
  many: "tall",
  y: [
    ["@lfem", "med", "", "%"],
    ["@laar", "med", "", "%"],
  ],
  x: [["Tema"], ["Hva det handler om"], ["@lvei"]],
  by: ["@lvei", "Hva det handler om"],
  try: [
    ["Hvor mye går riktig vei?", "n", "Hva det handler om", { ask: "na", by: "@lvei", kinds: null, next: "Er det de samme menneskene som får det dårligere på flere områder?" }],
    ["Hva har endret seg mest på fem år?", "@lfem", "rad", { ask: "na", by: "@lvei", kinds: null, next: "Hvilken av endringene har du merket selv?" }],
    ["Går det samme veien nå som før?", "@laar", "@lfem", { ask: "fram", by: "@lvei", kinds: null, next: "Hvilke av dem har snudd det siste året?" }],
    ["Hvilke temaer har flest tall som går feil vei?", "n", "Tema", { ask: "prob", by: "@lvei", kinds: null, look: "Dårligere", next: "Hvem har ansvar for å snu det?" }],
    ["Hva har endret seg mest det siste året?", "@laar", "rad", { ask: "valg", by: "@lvei", kinds: null, next: "Er det en tilfeldig endring, eller starten på noe?" }],
  ],
  src: [["SSB", "https://www.ssb.no/statbank"]],
};
