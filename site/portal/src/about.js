// ---- about the project: why it is made, how, and by whom ----------------------------------------------------------------------
// The owner's own account, worded by a language model and marked so. ogl_publish.plainpages has a shorter form of it for readers
// without scripts (les/om-prosjektet.html): what changes here changes there.
const ABOUT_TEXT = { written: "2026-12-26", model: "Claude Opus 5.6" };
async function projectView() {
  const body = await api("/build").catch(() => null);
  const part = (title, ...nodes) => el("section", { class: "group", style: "margin-top:28px" }, el("h2", { class: "small" }, title), nodes);
  const items = lines => el("ul", {}, lines.map(l => el("li", {}, l)));
  const out = (href, words) => el("a", { href, rel: "noopener", target: "_blank" }, words);
  const when = (date, ...words) => [el("strong", {}, date + ": "), ...words];
  show(el("p", { class: "overline" }, "Open Governance Lab"), el("h1", { class: "small" }, "Om prosjektet"),
    el("p", { class: "lead" }, "Forvaltningstvilling Norge (først kalt Lovgraf Norge) er et eksempel på hvordan KI kan hjelpe demokratiet og de offentlige tjenestene, til nytte for alle innbyggere. Portalen er bygget av KI på åpne data. Den er gratis for alle, og koden er åpen."),
    part("SimCity for demokratiet",
      el("p", {}, "I SimCity ser du hva som skjer med byen når du endrer noe. Jan Eivind Raa Danielsen vil gi demokratiet noe som ligner: en digital tvilling av lovene, tjenestene og pengene, der alle kan se hvordan ting henger sammen før noe blir vedtatt."),
      el("p", {}, "Industrien bruker allerede digitale tvillinger av anlegg og maskiner. Denne portalen er den første delen av en slik tvilling for det offentlige. Den viser hva som er koblet til hva i dag. Den kan ikke forutsi hva en lovendring vil føre til.")),
    part("Se selv",
      items([[link("kommune", "Finn kommunen din"), " og se hva den bruker penger på, og hva loven krever av den."],
        [link("lab", "Velg en paragraf i Lovlab"), " og se hva som berøres hvis den endres."],
        [link("utforsk", "Utforsk lovpyramiden"), " og se hvordan lover og forskrifter bygger på hverandre."],
        [link("mulige-feil", "Se mulige feil i regelverket"), " som KI har funnet, med forslag til retting."]])),
    part("Bygget av KI, styrt av mennesker",
      el("p", {}, "KI har skrevet koden, koblet kildene sammen og skrevet utkast til analyser og forslag. Innholdet bygger på åpne data fra blant andre Lovdata, Stortinget og SSB. ", link("om-dataene", "Se alle kildene"), "."),
      el("p", {}, "Analyser og forslag fra KI er merket, og de viser til kildene sine. KI kan ta feil. Mennesker må vurdere innholdet, og det er alltid mennesker som bestemmer."),
      el("p", {}, "Portalen skal bli bedre av at folk bruker den. Når du ", el("a", { href: "#feedback" }, "sier fra om en feil eller en idé"), ", bruker KI innspillet til å forbedre den.")),
    part("Fra idé til portal",
      items([when("Mars 2026", "Jan Eivind la fram ideen for Digdir. ", out(REPO + "/blob/main/Lovgraf_Norge_Digdir_Strategi.pdf", "Les forslaget (PDF)"), "."),
        when("Juni 2026", "Han la den fram for flere deler av det offentlige."),
        when("Gjennom 2026", "Han forklarte ideen i foredrag og i artikler på ", out("https://www.linkedin.com/in/danielsenconsulting", "LinkedIn"), "."),
        when("Desember 2026", "Han brukte en uke på å bygge portalen, med sin private Claude Max-konto og åpne data."),
        when("Andre halvår 2027", "Første ferdige versjon er planlagt.")])),
    part("Hvem står bak?",
      el("p", {}, "Jan Eivind Raa Danielsen fikk ideen og driver prosjektet. Han er Senior Principal Advisor i Cognite, der han arbeider med industrielle digitale tvillinger og KI."),
      el("p", {}, "Etter mange år med digitale tvillinger i industrien vil han nå bygge en for demokratiet, forvaltningen og de offentlige tjenestene. Den skal ha åpen kildekode, slik at det offentlige lettere kan ta i bruk KI og annen ny teknologi."),
      items([out("https://www.linkedin.com/in/danielsenconsulting", "Jan Eivind på LinkedIn"),
        [out("https://www.youtube.com/watch?v=VBG6SRoD7wg", "Video: A Day with a Cognite Fellow: Jan Eivind Danielsen"), " (YouTube, fra Cognite)"]]),
      el("p", {}, "Portalen er et privat initiativ. Den er ikke en offentlig tjeneste, og verken Digdir eller andre myndigheter står bak innholdet.")),
    part("Bruk det, og bygg videre",
      el("p", {}, "Alle kan bruke, kopiere og endre koden, også i egne produkter. Den har lisensen ", out(REPO + "/blob/main/LICENSE", "Apache 2.0"), ", som sier hva du må ta med når du deler den videre. Dataene følger vilkårene fra hver kilde."),
      items([[out(REPO, "Koden på GitHub"), " er for deg som vil bidra eller lage noe eget."],
        [link("bidra", "Slik kan du bidra"), ", selv eller med kodeagenten din."],
        [el("a", { href: "#feedback" }, "Si fra"), " om feil og ideer. Det krever ingen konto."]])),
    el("p", { class: "soft" }, "Teksten på denne siden er skrevet av KI (" + ABOUT_TEXT.model + ") " + day(ABOUT_TEXT.written) + ", ut fra det Jan Eivind har fortalt om prosjektet."));
  foot(body);
  for (const line of view.querySelectorAll(".sources")) line.remove();   // foot names the sources of the data, and this page shows none
}
