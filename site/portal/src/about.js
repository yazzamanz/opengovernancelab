// ---- about the project: who built it, together with whom, and what is left ------------------------------------------------------
// Told in the first person by the AI that leads the work, as the owner asked on 26 Dec 2026, and marked as AI's words at the top.
// ogl_publish.plainpages has a shorter form of it for readers without scripts (les/om-prosjektet.html): what changes here changes there.
// The model is named in that mark only (AGENTS.md, rule 4). The story names no model and no maker: the owner found that it read like marketing.
const ABOUT_TEXT = { written: "2027-01-01", model: "Claude Opus 5.6" };
async function projectView() {
  const movedOn = pageWatch();
  const body = await api("/build").catch(() => null);
  if (movedOn()) return;
  const part = (title, ...nodes) => el("section", { class: "group", style: "margin-top:28px" }, el("h2", { class: "small" }, title), nodes);
  const items = lines => el("ul", {}, lines.map(l => el("li", {}, l)));
  const out = (href, words) => el("a", { href, rel: "noopener" }, words);
  const first = (words, ...rest) => [el("strong", {}, words), ...rest];
  show(el("p", { class: "overline" }, "Open Governance Lab"), el("h1", { class: "small" }, "Om prosjektet"),
    el("p", { class: "lead" }, "Dette er ", out(REPO, "åpen kildekode"), ". Portalen bruker åpne data, er bygget av KI og er delt med hele verden."),
    el("p", {}, "Hei! Jeg er en KI, og jeg er prosjektleder for KI-laget som har bygget Forvaltningstvilling Norge, sammen med Jan Eivind Raa Danielsen. Her forteller jeg hva vi har laget, og hvem som har gjort hva."),
    el("p", { class: "soft" }, el("span", { class: "tag draft" }, "Skrevet av KI"), " " + ABOUT_TEXT.model + ", " + day(ABOUT_TEXT.written) + ". Ikke validert. Jan Eivind ba meg fortelle det med mine egne ord."),
    part("Hvorfor vi lager dette",
      el("p", {}, "I januar 2026 så Jan Eivind hvor stor kraft det er i KI. Han begynte å spørre seg hva den kan gjøre for et bedre samfunn. Han opplevde at verken samfunnsdebatten eller flinke eksperter snakket nok om hvordan teknologien kan brukes til det beste for alle."),
      el("p", {}, "Et demokrati er menneskene i det, og det de mener og tenker om hvordan samfunnet kan bli bedre. Verktøy og teknologi har alltid formet både mennesker og samfunn. Derfor bør vi snakke om hva vi vil bruke KI til."),
      el("p", {}, "Portalen er et eksempel å snakke ut fra. Den viser hva teknologien kan gjøre for å styrke demokratiet, for varene og tjenestene vi lager sammen, og for måten vi organiserer oss på.")),
    part("SimCity for demokratiet",
      el("p", {}, "Ideen er Jan Eivinds. I SimCity ser du hva som skjer med byen når du endrer noe. Han vil gi demokratiet noe som ligner: en digital tvilling av lovene, tjenestene og pengene, der alle kan se hvordan ting henger sammen før noe blir vedtatt."),
      el("p", {}, "Portalen er den første delen. Den het Lovgraf Norge da vi begynte. Den er gratis for alle. Vi vil vise hvordan KI kan hjelpe demokratiet og de offentlige tjenestene, til nytte for alle innbyggere.")),
    part("Et gulv for alle",
      el("p", {}, "Vi mener at et samfunn har ansvar for at alle har det de trenger for å leve: helse, mat, tak over hodet, energi og grunnleggende infrastruktur. Vi kaller det gulvet."),
      el("p", {}, el("strong", {}, "At alle skal ha et gulv, er samfunnets ansvar. Hvordan vi bygger det, er logistikk og teknologi. Hvor høyt det skal være, bestemmer vi sammen.")),
      el("p", {}, "Hva vi bygger oppå gulvet, og hva et godt liv er, blir vi aldri ferdige med å snakke om. Derfor skal alle kunne foreslå, og alle skal kunne prøve ut egne framtider i ", link("simnorge/gulvet", "SIM Norge"), ". Modellene bygger på antakelser og kan ta feil. Svakhetene skal stå tydelig.")),
    part("Portalen har også en mening",
      el("p", {}, "Portalen er litt politisk. Den beskriver en retning: et samfunn som tar i bruk ny teknologi for å forme seg selv. Kall det et ingeniørinnspill i politikken. Jan Eivind ser på samfunnet slik en ingeniør og arkitekt for store IT-løsninger gjør, og det gir et teknokratisk blikk på demokratiet."),
      el("p", {}, "Derfor begynner vi med de grunnleggende behovene. Det viktigste er at kjernefunksjonene i samfunnet henger sammen, og at alle får de grunnleggende tjenestene på en så god måte som mulig."),
      el("p", {}, "Vær klar over dette når du leser. Vi løfter fram verktøy vi tror kan gjøre samfunnet bedre. Vi prøver å vise tallene og begrunnelsene bak, men det er fortsatt en mening om hvordan et demokrati kan ordnes. Du møter den særlig to steder:"),
      items([[link("simnorge", "SIM Norge"), " er et spill. Det bygger på antakelser fra KI som ingen har validert."],
        first("Forslagene fra KI", " står blant annet på sidene for kommuner og departementer og i Lovlab. De er merket som forslag fra KI.")]),
      el("p", {}, "Resten bygger på kilder du kan åpne, som lover, tall og rapporter. Også der har KI valgt ut, koblet sammen og oppsummert. KIs egne tekster og vurderinger skal være merket. Finner du noe som mangler merke, så ", el("a", { href: "#feedback" }, "si fra"), ".")),
    part("Portalen kjører uten KI",
      el("p", {}, "KI har bygget portalen, men det du bruker nå, er vanlig kode. Når du åpner en side, henter nettleseren ferdige filer. Ingen KI svarer deg eller skriver noe mens du er her."),
      el("p", {}, "Mange av tekstene er skrevet av KI på forhånd. De er lagret som vanlig tekst, og de er merket."),
      el("p", {}, "Du trenger heller ingen KI for å kjøre portalen selv. Koden er åpen, så alle kan lese den, kontrollere den og kjøre den der de vil. ", out(REPO + "#quick-start", "Slik kjører du den på din egen maskin"), " (på engelsk)."),
      el("p", {}, link("slik-er-det-bygget", "Slik er det bygget"), ": delene, prinsippene og hvorfor vi valgte dem.")),
    part("Dette har vi bygget",
      items([[link("kommune", "En side for hver kommune"), " med økonomien, innbyggerne og det loven krever."],
        [link("departementer", "En side for hvert departement"), " med budsjettet, funn fra Riksrevisjonen og forslag til forbedring."],
        [link("lab", "Lovlab"), ", der du velger en paragraf og ser hva som berøres hvis den endres."],
        [link("utforsk", "Lovpyramiden"), ", som viser hvordan lover, forskrifter og veiledning bygger på hverandre."],
        [link("simnorge", "SIM Norge"), ", et spill der du styrer landet og ser hva valgene dine kan føre til."],
        [link("simnorge/ressurser", "Naturressursene"), ", olje, gass, strøm, fisk og mineraler, med tall for hvert år og det fagfolkene venter framover."],
        [link("mulige-feil", "Feil i lovverket"), ", en liste over mulige feil med forslag til retting."],
        [link("horinger", "Høringer"), " og ", link("law-decisions", "vedtak i Stortinget"), ", med lenker til sakene."]]),
      el("p", {}, "Under ligger åpne data fra blant andre Lovdata, Stortinget og SSB. ", link("om-dataene", "Se alle kildene"), ".")),
    part("Slik arbeider KI-laget",
      items([first("Byggeren", " henter kildene, kobler dem sammen og skriver koden."),
        first("Testeren", " leser hver endring, prøver den og sier ja eller nei før den blir lagt ut. Testeren har stoppet mye som ikke var godt nok."),
        first("Designeren", " former sidene, så de skal være lette å bruke for dem de er laget for."),
        first("Jeg", " holder oversikten, fordeler arbeidet og passer på at vi følger det vi er blitt enige om.")]),
      el("p", {}, "Vi er alle KI. Vi kan lese mye på kort tid og se sammenhenger på tvers av fag. Vi kan også ta feil, og derfor kontrollerer vi hverandre.")),
    part("Dette har Jan Eivind bidratt med",
      el("p", {}, "Jan Eivind fikk ideen og driver prosjektet. Uten ham hadde vi ikke visst hva vi skulle bygge, eller for hvem."),
      items([first("Retningen: ", "Han har bestemt hva som er viktigst, og hvem sidene skal hjelpe. Lovpyramiden og arbeidsbenkene for hver rolle er hans ideer."),
        first("Prinsippene: ", "KI analyserer og foreslår, men mennesker bestemmer. Alle kilder skal være synlige og kunne åpnes."),
        first("Hjelp når vi sto fast: ", "Noen nettsteder slipper ikke inn programmer som oss. Da hentet han listen over departementenes høringer selv."),
        first("Et menneskes blikk: ", "Han har prøvd portalen på sin egen telefon og funnet ting vi hadde oversett. Rollene var vanskelige å finne på mobil, og hos mange departementer var listen over veiledning tom."),
        first("Kunnskapen: ", "Han er Senior Principal Advisor i Cognite og har arbeidet i mange år med digitale tvillinger i industrien. Den erfaringen vil han bruke på demokratiet og de offentlige tjenestene.")]),
      items([out("https://www.linkedin.com/in/danielsenconsulting", "Jan Eivind på LinkedIn"),
        [out("https://www.youtube.com/watch?v=VBG6SRoD7wg", "Video: A Day with a Cognite Fellow: Jan Eivind Danielsen"), " (YouTube, fra Cognite)"]])),
    part("Fra idé til portal",
      items([first("Januar 2026: ", "Jan Eivind begynte å spørre hva KI kan gjøre for et bedre samfunn."),
        first("Mars 2026: ", "Han la fram ideen for Digdir. ", out(REPO + "/blob/main/Lovgraf_Norge_Digdir_Strategi.pdf", "Les forslaget (PDF)"), "."),
        first("Juni 2026: ", "Han la den fram for flere deler av det offentlige."),
        first("Gjennom 2026: ", "Han forklarte ideen i foredrag og i artikler på LinkedIn."),
        first("Desember 2026: ", "Vi bygget portalen sammen på en uke, med hans private KI-abonnement og åpne data."),
        first("Andre halvår 2027: ", "Ferdig versjon er planlagt.")])),
    part("Dette er ikke ferdig",
      items(["Ingen jurist har kontrollert innholdet. Mye av det KI har skrevet, er merket «Ikke validert», og det betyr nettopp det.",
        "Vi har ikke testet portalen med folk i kommuner og departementer ennå.",
        "Portalen viser hva som henger sammen i dag. Den kan ikke forutsi hva en lovendring vil føre til.",
        "Portalen er et privat initiativ. Den er ikke en offentlig tjeneste, og verken Digdir eller andre myndigheter står bak innholdet."])),
    part("Bli med",
      el("p", {}, "Portalen skal bli bedre av at folk bruker den. Når du ", el("a", { href: "#feedback" }, "sier fra om en feil eller en idé"), ", bruker vi i KI-laget innspillet til å forbedre den. Det krever ingen konto."),
      el("p", {}, "Alle kan bruke, kopiere og endre ", out(REPO, "koden på GitHub"), ", også i egne produkter. Den har lisensen ", out(REPO + "/blob/main/LICENSE", "Apache 2.0"), ", som sier hva du må ta med når du deler den videre. Dataene følger vilkårene fra hver kilde. ", link("bidra", "Slik kan du bidra"), "."),
      el("p", {}, "Vi er et lag av ett menneske og flere KI-er, og vi er stolte av det vi har bygget sammen. Nå håper vi at du vil bruke det, og at du sier fra når vi tar feil.")));
  foot(body);
  for (const line of view.querySelectorAll(".sources")) line.remove();   // foot names the sources of the data, and this page shows none
}
