function omBody(t) {
  const p = (...x) => el("p", {}, x),
    ul = (L) =>
      el(
        "ul",
        {},
        L.filter(Boolean).map((x) => el("li", {}, x)),
      ),
    b = (w) => el("b", {}, w),
    h = (w) => el("h3", {}, w),
    fb = (w) => el("button", { type: "button", class: "lnk", onclick: () => feedback() }, w),
    D = DATA.docs,
    cnt = (k) => D.reduce((n, d) => n + (d[1] === k ? 1 : 0), 0);
  if (t === "prosjekt")
    return [
      p("Dette er ", out(REPO2, "åpen kildekode"), ". Portalen bruker åpne data, er bygget av KI og er delt med hele verden."),
      p(
        "Forvaltningstvilling Norge er en digital tvilling av norsk forvaltning. Den viser hvordan lover, tjenester, penger og myndigheter henger sammen, og hva som kan bli berørt når noe endres.",
      ),
      h("Hvorfor"),
      p(
        "Beslutninger i det offentlige treffer på tvers av fag, sektorer og forvaltningsnivåer. Oversikten er spredt på mange kilder, og få har tid til å lese alle. Kunstig intelligens gjør det mulig å lese dem samlet. Prosjektet viser hvordan teknologien kan gi folkevalgte, forvaltning og innbyggere et bedre grunnlag for å diskutere og bestemme.",
      ),
      h("Et gulv for alle"),
      p(
        "Vi mener at et samfunn har ansvar for at alle har det de trenger for å leve: helse, mat, tak over hodet, energi og grunnleggende infrastruktur. Vi kaller det gulvet. Teknologi bør brukes til å sikre det på en god og effektiv måte.",
      ),
      el(
        "blockquote",
        {},
        "At alle skal ha et gulv, er samfunnets ansvar. Hvordan vi bygger det, er logistikk og teknologi. Hvor høyt det skal være, bestemmer vi sammen.",
      ),
      p(
        "Hva vi bygger oppå gulvet, og hva et godt liv er, blir vi aldri ferdige med å snakke om. Det er i den samtalen vi finner ut hvilket samfunn vi vil ha. Derfor skal alle kunne foreslå, og alle skal kunne prøve ut egne framtider i ",
        out(old("simnorge/gulvet"), "SIM Norge"),
        ".",
      ),
      h("Hva tallene ikke kan si"),
      ul([
        [
          b("Modellene kan ta feil. "),
          "De bygger på det vi vet i dag, og på antakelser. Framtiden kan bli annerledes. Derfor kan du se og endre antakelsene i SIM Norge. Modellene må stadig bli bedre, og svakhetene skal stå tydelig.",
        ],
        [
          b("Hvordan folk har det, teller også. "),
          "Vi bruker ",
          out("https://www.ssb.no/sosiale-forhold-og-kriminalitet/levekar/statistikk/livskvalitet", "SSBs undersøkelse om livskvalitet"),
          ", blant annet om hvor fornøyde folk er med livet, om psykisk helse og om ensomhet. Tallene gjelder grupper, aldri enkeltpersoner.",
        ],
        [
          b("Folk må si selv hva de vil. "),
          "Tall om hva folk gjør, viser ikke hva de ønsker seg. Demokrati er mer enn å levere tjenester. Det er også å diskutere hvilke mål vi skal ha. Det skriver også filosofen Daniel Innerarity i ",
          out("https://cadmus.eui.eu/entities/publication/71c5f007-527b-52a7-af2c-f07ab7295773", "en rapport utgitt av UNESCO"),
          " (2024, side 17 og 18, på engelsk).",
        ],
      ]),
      omLoop(),
      h("Prinsipper"),
      ul([
        [b("Mennesker bestemmer. "), "KI analyserer, stiller spørsmål og foreslår. Den avgjør ingenting."],
        [b("Kildene er synlige. "), "Tall og regler lenker til stedet de kommer fra."],
        [b("KI er merket. "), "Tekst og koblinger laget av KI har et eget merke og er ikke kontrollert av fagfolk."],
        [b("Alt er åpent. "), "Koden og metodene kan leses, kontrolleres og brukes av alle."],
      ]),
      h("Hvem står bak"),
      p(
        "Prosjektet er startet og eies av Jan Eivind Raa Danielsen, Senior Principal Advisor i Cognite, med mange års erfaring med digitale tvillinger i industrien. Det er et privat initiativ under navnet Open Governance Lab. Utviklingen gjøres sammen med et lag av KI-agenter, der én bygger, én tester og én utformer flatene.",
      ),
      h("Status"),
      p(
        "Dette er en betaversjon. Ingen jurist har kontrollert innholdet, og løsningen er ikke prøvd ut med kommuner og departementer ennå. En ferdig versjon er planlagt til andre halvår 2027.",
      ),
      p(
        "Løsningen er ikke en offentlig tjeneste, og ingen myndighet står bak innholdet. SIM Norge og forslagene fra KI bygger på antakelser og uttrykker en retning. De er ikke en prognose eller en fasit.",
      ),
      el(
        "div",
        { class: "acts" },
        out(REPO2, "Koden på GitHub"),
        out("../#forside", "Den tidligere forsiden"),
        out(REPO2 + "/blob/main/Lovgraf_Norge_Digdir_Strategi.pdf", "Forslaget til Digdir, mars 2026 (PDF)"),
        out("https://www.youtube.com/watch?v=VBG6SRoD7wg", "Video om Jan Eivind, fra Cognite"),
      ),
    ];
  if (t === "data")
    return [
      p(
        "Alt innhold bygger på åpne kilder. " +
          (ABOUT?.law_read_to ? "Lovene er lest " + say(num(ABOUT.law_read_to)) + ". " : "") +
          "Opplysningene oppdateres når en ny versjon legges ut, ikke fortløpende.",
      ),
      el(
        "ul",
        { class: "omn" },
        [
          [nf(cnt(0)), "lover"],
          [nf(cnt(1)), "sentrale forskrifter"],
          [nf(DATA.services.length), "offentlige tjenester"],
          [nf(cnt(4)), "skjemaer"],
          [nf(DATA.kom.rows.length), "kommuner"],
          [nf(DATA.eu.length), "nye EU-regler som ingen norsk regel nevner"],
        ].map(([a, w]) => el("li", {}, el("b", {}, a), el("span", {}, w))),
      ),
      h("Slik leser du merkene"),
      ul([
        ["Det som ikke har noe merke, er lest fra kilden eller talt opp fra den."],
        [
          el("span", { class: "omk" }, kib("Slik ser merket ut. Trykk på det der det står, for å se hva KI har gjort.")),
          "betyr at KI har skrevet, koblet eller foreslått noe. Det er ikke kontrollert av fagfolk.",
        ],
        ["«Ikke funnet» betyr at vi ikke har funnet opplysningen. Det betyr ikke at den mangler."],
      ]),
      h("Kilder"),
      el(
        "ul",
        { class: "oms" },
        SRC2.map(([n, u, w]) => el("li", {}, out(u, n), el("span", { class: "soft" }, typeof w === "function" ? w() : w))),
      ),
      p("Flere kilder brukes på enkelte flater. De står under «Kilder og forbehold» og i detaljene for hver rad."),
      h("Forbehold"),
      ul([
        "Bare gjeldende lover og sentrale forskrifter er med. At et dokument mangler her, betyr ikke at det er opphevet.",
        "Innholdet er ikke juridisk rådgivning. Les alltid regelen hos Lovdata før du bruker den.",
        "Hver kilde har egne vilkår for bruk. Koden har lisensen Apache 2.0.",
        "Privatpersoner navngis ikke. Representanter på Stortinget står bare med navn når det er en del av tittelen på en sak.",
      ]),
      el("div", { class: "acts" }, fb("Meld fra om en feil i dataene")),
    ];
  if (t === "personvern")
    return [
      p("Du kan bruke Forvaltningstvilling Norge uten å si hvem du er. Her står det viktigste om hva som lagres, og hva som sendes."),
      ul([
        [b("Ingen innlogging og ingen informasjonskapsler. "), "Vi viser ingen annonser."],
        [b("Valgene dine ligger i din egen nettleser. "), "De sendes ikke til oss og deles ikke med noen, med mindre du selv sender en tilbakemelding eller deler en lenke."],
        [b("Ingen KI kjører mens du leser. "), "Nettstedet sender ikke det du velger eller skriver her, til en KI."],
      ]),
      h("Lagret i nettleseren din"),
      p(
        "Nettstedet bruker nettleserens lokale lagring til å huske hvor du var: flaten du sist så på, kommunen du har låst til, filtre, søk og kolonner, visninger du har lagret, størrelsen på rutene, veien din i SIM Norge og utkast i Lovlab. Verktøyene husker også utkastene du skriver der. Alt ligger der til du sletter det.",
      ),
      // Only while a code is asked for (core/publish/ogl_publish/testgate.py)
      window.testPeriod &&
        p(
          "I testperioden husker nettleseren også at koden du skrev, var riktig. Alle testere får den samme koden, så den viser ikke hvem du er. Ber du om den på LinkedIn, bruker vi navnet ditt og det du skriver, bare til å svare deg om testen.",
        ),
      omForget(),
      h("Når noe forlater nettleseren"),
      ul([
        [
          b("Du sender en tilbakemelding. "),
          "Den blir en offentlig sak på GitHub. Med følger teksten din, kilden, hvilken flate og hvilket bilde du sto på, tiden, filtrene og det du hadde åpnet der, størrelsen på vinduet og kommunen du har låst til. Ord du har søkt med, følger ikke med. Krysser du av for å bli nevnt eller takket, står det også der. Da nevner vi deg først når du har bekreftet det fra din egen GitHub-konto. Vi bruker KI når vi leser og følger opp sakene. Ikke skriv personopplysninger.",
        ],
        [
          b("Du deler en lenke. "),
          "Lenken inneholder visningen, for eksempel filtre, søk, kommune og rader du har valgt. Alle som får lenken, ser det samme.",
        ],
        [
          b("Du åpner en side. "),
          "Nettstedet ligger hos Netlify, et amerikansk selskap. Netlify får IP-adressen din og hvilke filer nettleseren henter, og logger IP-adresser for å finne feil og stoppe angrep.",
        ],
        // Netlify puts this script in the page while the owner has its speed measurement on. It is told when it is there, as in portal/src/privacy.js.
        $("netlify-rum-container") && [
          b("Netlify måler farten. "),
          "Et skript fra Netlify sender nettleser, operativsystem, type enhet, skjermstørrelse, adressen, tidspunktet og hvor raskt siden ble lastet. Det bruker ikke informasjonskapsler.",
        ],
      ]),
      h("Når vi teller sider"),
      p(
        "Vi teller hvilke sider som åpnes, ikke hvem som åpner dem. Her på de nye flatene teller vi bare hvilken flate det er, ikke hvilken kommune du har valgt. På verktøyene og de tidligere sidene teller vi også hvilken kommune siden handler om.",
      ),
      p(
        "Vi teller også besøk fra nettverk med en kommunes navn. Da bruker vi IP-adressen til ett oppslag i internettets navnetjeneste, men lagrer den ikke. I en liten kommune kan tallet handle om få personer, så det er bare den ansvarlige for nettstedet som ser det.",
      ),
      omCount(),
      h("Hvor innholdet kommer fra"),
      p(
        "Lover, tall og tjenester kommer fra åpne kilder, ikke fra dem som bruker nettstedet. ",
        el("button", { type: "button", class: "lnk", onclick: () => omGo("data") }, "Se kildene"),
      ),
      h("Ansvar og rettigheter"),
      p(
        "Jan Eivind Raa Danielsen er ansvarlig for personopplysningene. Du kan be om å få se, rette eller slette opplysninger om deg. ",
        el("button", { type: "button", class: "lnk", onclick: () => omGo("kontakt") }, "Ta kontakt"),
      ),
      p("Teksten er skrevet av KI ut fra hvordan koden virker. Ingen jurist har kontrollert den."),
      el(
        "div",
        { class: "acts" },
        out("https://forvaltningstvilling.no/#personvern", "Les alt om personvern"),
        out(REPO2 + "/blob/main/site/tvilling/src/tilstand.js", "Koden som lagrer valgene"),
      ),
    ];
  if (t === "verktoy")
    return [
      p("Her lager du et notat, et svar eller en plan, og ser hele landet samlet. Verktøyene åpnes i et nytt vindu."),
      toolAll(),
      h("Sider for hvert område"),
      p("Hva som er på vei, og hva som må bestemmes, for den som arbeider med området."),
      areaAll(),
      p("Tekst KI har skrevet i verktøyene, er merket der den står. Du bestemmer hva som blir med."),
    ];
  if (t === "bidra") {
    // The two ways to give AI capacity (issue #1531): shown when the file from the build has them, and the whole of it stands on the page #bidra
    const give = el("div", { hidden: "" });
    askFile("../data/on_the_way.json").then(
      (f) => {
        if (!f.giving) return;
        give.append(
          h("Gi KI-kraft"),
          p("Velg et ønske, og la din egen KI gjøre jobben på abonnementet ditt. Ikke del innlogging eller API-nøkkel med oss. Vi spør aldri om det."),
          h("Gi penger til KI-kraft"),
          p("Støtt prosjektet én gang eller hver måned. En gave kan løfte et ønske i køen, men endrer aldri fakta, funn eller konklusjoner."),
          el("div", { class: "acts" }, out("../#bidra", "Se ønskene"), out(f.giving.sponsors, "Støtt på GitHub Sponsors")),
        );
        give.hidden = false;
      },
      () => {}, // without the file there is nothing to show, and the rest of the window stands
    );
    return [
      p("Prosjektet blir bedre når flere bruker det, stiller spørsmål og retter opp. Du trenger ikke kunne programmere for å bidra."),
      give,
      h("Meld fra"),
      p(
        "Har du funnet en feil, eller har du et forslag? ",
        fb("Skriv en tilbakemelding"),
        ". Du trenger ingen konto. Gjelder det innholdet, legger du ved en lenke til kilden som viser hva som er riktig.",
      ),
      h("Del fagkunnskapen din"),
      p(
        "Koblingene mellom lover, tjenester og ansvar er foreslått av KI. Kjenner du et fagområde, er en gjennomgang av dem svært verdifull. Velg «Faglig vurdering» i skjemaet, eller ta kontakt.",
      ),
      h("Bidra med kode"),
      ul([
        [
          "Se ",
          out(REPO2 + "/issues", "åpne oppgaver"),
          ". De som er merket ",
          out(REPO2 + "/issues?q=is%3Aissue+is%3Aopen+label%3Aagent-ready", "agent-ready"),
          ", er klare til å tas.",
        ],
        [
          "Les ",
          out(REPO2 + "/blob/main/CONTRIBUTING.md", "hvordan du bidrar"),
          ". Bruker du en kodeagent, leser den ",
          out(REPO2 + "/blob/main/AGENTS.md", "AGENTS.md"),
          ".",
        ],
        "Lever endringen som en pull request. Alle endringer blir lest og testet før de tas inn.",
      ]),
      h("Bruk det selv"),
      p("Koden kan brukes, endres og deles, også i egne produkter, under lisensen ", out(REPO2 + "/blob/main/LICENSE", "Apache 2.0"), "."),
    ];
  }
  return [
    p("Ta gjerne kontakt om samarbeid, foredrag, pilotprosjekter eller spørsmål om innholdet."),
    el(
      "div",
      { class: "omc" },
      [
        [
          "send",
          "E-post",
          // The owner has given their address for both pages, in Norwegian and in English (privacy.OWN_ADDRESS)
          el("a", { href: "mailto:" + OMAIL }, OMAIL),
          el(
            "button",
            {
              type: "button",
              class: "btn",
              onclick: async (e) => {
                const k = e.currentTarget;
                try {
                  await navigator.clipboard.writeText(OMAIL);
                  k.textContent = "Kopiert";
                } catch {
                  k.textContent = "Marker og kopier";
                }
              },
            },
            "Kopier",
          ),
        ],
        ["aud", "LinkedIn", out(LINKIN, "Jan Eivind Raa Danielsen")],
        ["insta", "Instagram", out("https://www.instagram.com/yazzamanz/", "@yazzamanz")],
        ["link", "GitHub", out(REPO2, "yazzamanz/opengovernancelab")],
      ].map(([i, w, ...x]) => el("div", {}, ico(i, 18), el("span", { class: "soft" }, w), ...x)),
    ),
    p("Gjelder det en feil eller et forslag, er ", fb("tilbakemeldingsskjemaet"), " raskest. Da kan saken følges."),
  ];
}
/* Another part of the window, with the focus on its button */
function omGo(t) {
  omOpen(t);
  $("omd").querySelector("[data-o=" + t + "]").focus();
}
/* Deletes what every page of this site has kept in the browser, as «Slett alt» in portal/src/privacy.js does. The page is loaded again, for it
   holds the choices itself and would keep them anew. Asked twice, since a draft is gone for good. */
function omForget() {
  const says = el("p", { role: "status" }),
    first = el("button", { type: "button", class: "btn", onclick: () => open2(true) }, "Slett alt som er lagret i denne nettleseren"),
    sure = el("button", { type: "button", class: "btn", onclick: () => wipe() }, "Ja, slett"),
    ask = el(
      "div",
      { hidden: true },
      el("p", {}, "Utkast og visninger du har lagret, blir også borte og kan ikke hentes tilbake. Har du bedt om ikke å bli telt, må du velge det på nytt."),
      el("div", { class: "acts" }, sure, el("button", { type: "button", class: "btn", onclick: () => open2(false) }, "Avbryt")),
    ),
    open2 = (on) => {
      ask.hidden = !on;
      first.hidden = on;
      (on ? sure : first).focus();
    },
    wipe = () => {
      clearTimeout(keep.t);
      keep.p = 1; // nothing more is kept before the page is loaded again
      try {
        for (const s of [localStorage, sessionStorage]) for (const k of Object.keys(s)) if (k.startsWith("lovgraf")) s.removeItem(k);
      } catch {
        keep.p = 0;
        says.textContent = "Nettleseren lot oss ikke slette. Du kan slette nettstedsdata i innstillingene i nettleseren.";
        return;
      }
      ask.hidden = true;
      says.textContent = "Alt er slettet fra denne nettleseren. Siden lastes på nytt.";
      setTimeout(() => location.reload(), 1500);
    };
  return el("div", {}, first, ask, says);
}
function omOpen(t = "prosjekt") {
  const D = $("omd"),
    box = el("div", { class: "omb" }, ...omBody(t));
  D.replaceChildren(
    el(
      "header",
      {},
      el("h2", { id: "omh" }, "Forvaltningstvilling Norge"),
      el("button", { type: "button", class: "btn", onclick: () => D.close() }, "Lukk"),
    ),
    el(
      "div",
      { class: "sdn", role: "group", "aria-label": "Deler" },
      OMT.map(([k, w]) =>
        el(
          "button",
          {
            type: "button",
            "aria-pressed": k === t,
            "data-o": k,
            onclick: () => omGo(k),
          },
          w,
        ),
      ),
    ),
    box,
    t === "kontakt" ? "" : el("footer", {}, kib("KI har skrevet teksten på oppdrag fra prosjekteieren.", { personvern: "31. desember 2026", prosjekt: "1. januar 2027" }[t])),
  );
  D.setAttribute("aria-labelledby", "omh");
  if (!D.open) D.showModal();
  box.scrollTop = 0;
}
/* The same questions as the form on the live site. On that address it sends; anywhere else it hands the text over. */
// While only testers are let in, the button is large and says what it is for (the owner, 1 Jan 2027). The page with the code tells them to use it.
const REPORT = () => (window.testPeriod ? "Rapporter feil og ideer" : "Tilbakemelding");
const FKIND = [
  ["feil", "Noe i innholdet er feil", 1],
  ["teknisk", "Noe virker ikke"],
  ["forslag", "Forslag til forbedring"],
  ["ide", "Idé til ny bruk"],
  ["vurdering", "Faglig vurdering av noe KI har laget", 1],
  ["kilde", "Tips om en kilde fra en kommune", 1],
  ["annet", "Annet, eller et spørsmål"],
];
/* Where the reader stands when the button is pressed, in words: whoever follows up goes there and sees the same thing. Chosen filters are named, but never
   a word the reader has typed in a search. The function that takes the report keeps the first 200 signs, so what matters most stands first. */
function standsAt() {
  const pic = A.views[S.view]?.[0],
    when = $("time").offsetParent ? ($("now").firstElementChild || $("now")).textContent.trim() : "",
    set = [
      ...fltOn().map(([k, v]) => FN[k] + ": " + v.map((x) => fW(k, x)).join(", ")),
      ...A.cols.filter((c) => fOf(c)?.in).map((c) => c.h + ": " + fOf(c).in.join(", ")),
    ].map((w) => (w.length > 50 ? w.slice(0, 49) + "…" : w));
  const name = PARTI[A.id]?.[0] || A.name,
    menu = navN();
  return [
    menu && menu !== name ? menu + ": " + name : name,
    pic && "bildet «" + pic + "»",
    sel && "åpnet: " + sel.name.slice(0, 60),
    store.lock && komName(store.lock),
    when,
    "vindu " + innerWidth + " × " + innerHeight,
    set.length && "filter: " + set.join("; "),
  ]
    .filter(Boolean)
    .join(", ");
}
function feedback() {
  $("omd").open && $("omd").close();
  const D = $("fbd"),
    st = (feedback.st ||= { kind: "", message: "", source: "", says: "" }),
    res = el("p", { class: "res", role: "status" }),
    need = () => FKIND.find((k) => k[0] === st.kind)?.[2],
    src = el(
      "div",
      { class: "fbs" },
      el("label", { for: "fbu" }, "Lenke til kilden"),
      el("input", {
        class: "f",
        type: "url",
        id: "fbu",
        maxlength: 1000,
        placeholder: "https://",
        value: st.source,
        oninput: (e) => (st.source = e.target.value),
      }),
      el("label", { for: "fby" }, "Hva sier kilden, og hvor står det?"),
      el("textarea", { class: "f", id: "fby", rows: 2, maxlength: 1500, oninput: (e) => (st.says = e.target.value) }, st.says),
      el("p", { class: "soft" }, "Vi endrer ikke innholdet uten en kilde som viser hva som er riktig."),
    ),
    sync = () => {
      src.hidden = !need();
      $("fbu") && ($("fbu").required = $("fby").required = !!need());
    },
    where = standsAt();
  const form = el(
    "form",
    {
      onsubmit: async (e) => {
        e.preventDefault();
        const live = location.hostname.replace(/^www\./, "") === "forvaltningstvilling.no",
          rep = {
            kind: st.kind,
            area: "",
            message: st.message,
            website: form.elements.website.value,
            page: location.pathname.slice(1, 40) + "#" + location.hash.slice(1, 80),
            view: where,
            build: "",
            ...(need() ? { source: st.source, says: st.says } : {}),
            ...(store.lock ? { kommune: store.lock } : {}),
            ...(form.elements.credit.checked ? { credit: "yes" } : {}),
            ...(form.elements.kudos.checked ? { kudos: "yes" } : {}),
          },
          go = form.querySelector("[type=submit]");
        if (live) {
          go.disabled = true;
          res.textContent = "Sender …";
          try {
            const r = await fetch("/api/feedback", {
                method: "POST",
                headers: { "content-type": "application/json" },
                body: JSON.stringify(rep),
              }),
              q = await r.json();
            if (r.status === 201) {
              st.kind = st.message = st.source = st.says = "";
              form.reset();
              form.querySelectorAll("[name=kind]").forEach((r) => (r.checked = false));
              sync();
              res.replaceChildren("Takk. Meldingen er lagt inn som ", out(q.url, "sak " + q.number + " på GitHub"), ".");
              if (rep.credit || rep.kudos)
                res.append(
                  " Du vil bli nevnt eller takket. Bekreft det med en kommentar i saken fra din egen GitHub-konto, og skriv om vi skal bruke brukernavnet eller navnet på profilen din. Uten kommentaren blir du ikke nevnt.",
                );
              return;
            }
            if (r.status === 400) {
              res.textContent = q.error || "Meldingen ble ikke tatt imot.";
              return;
            }
          } catch {
          } finally {
            go.disabled = false;
          }
        }
        const txt =
            FKIND.find((k) => k[0] === st.kind)[1] +
            "\nSide: " +
            where +
            (need() ? "\nKilde: " + st.source + "\nKilden sier: " + st.says : "") +
            (rep.credit ? "\nVil bli nevnt i endringen på GitHub" : "") +
            (rep.kudos ? "\nVil bli takket offentlig på nett" : "") +
            "\n\n" +
            st.message,
          ta = el("textarea", { class: "f", rows: 5, readonly: "", "aria-label": "Teksten din" }, txt);
        let ok = false;
        try {
          await navigator.clipboard.writeText(txt);
          ok = true;
        } catch {}
        res.replaceChildren(
          el("b", {}, live ? "Meldingen kunne ikke sendes nå. " : "Meldingen kan bare sendes fra forvaltningstvilling.no. "),
          ok
            ? "Teksten er kopiert. Lim den inn i skjemaet på nettstedet, så er den sendt."
            : "Kopier teksten under, og lim den inn i skjemaet på nettstedet.",
          ok ? "" : ta,
          el(
            "span",
            { class: "acts" },
            out(LIVE + "/#feedback", "Åpne skjemaet"),
            out(
              REPO2 +
                "/issues/new?labels=feedback&title=" +
                encodeURIComponent("[Portalen] " + st.message.replace(/\s+/g, " ").slice(0, 70)) +
                "&body=" +
                encodeURIComponent(txt.slice(0, 5000)),
              "Eller send på GitHub (krever konto)",
            ),
          ),
        );
      },
    },
    el(
      "p",
      { class: "fbn" },
      "Meldingen blir en ",
      el("b", {}, "offentlig"),
      " sak på GitHub. Ikke skriv navn, kontaktopplysninger eller andre personopplysninger.",
    ),
    el(
      "div",
      { class: "fbw" },
      el("b", {}, "Du melder fra om det du ser nå"),
      el("p", {}, where),
      el("p", {}, "Er feilen et annet sted? Lukk, gå dit, og trykk på knappen der. Det du har skrevet, blir stående."),
    ),
    el(
      "fieldset",
      {},
      el("legend", {}, "Hva gjelder det?"),
      FKIND.map(([k, w]) =>
        el(
          "label",
          {},
          el("input", {
            type: "radio",
            name: "kind",
            value: k,
            required: "",
            checked: st.kind === k ? "" : null,
            onchange: () => {
              st.kind = k;
              sync();
            },
          }),
          el("span", {}, w),
        ),
      ),
    ),
    el("label", { for: "fbm" }, "Beskriv det med egne ord"),
    el(
      "textarea",
      { class: "f", id: "fbm", rows: 4, maxlength: 4000, required: "", oninput: (e) => (st.message = e.target.value) },
      st.message,
    ),
    src,
    // Nothing is chosen for the reader, and no name is asked for: anyone could write another person's (issue #773)
    el(
      "fieldset",
      { "aria-describedby": "fbc" },
      el("legend", {}, "Vil du bli nevnt hvis vi bruker det? (valgfritt)"),
      [
        ["credit", "Ja, nevn meg i endringen på GitHub"],
        ["kudos", "Ja, dere kan takke meg offentlig på nett"],
      ].map(([k, w]) => el("label", {}, el("input", { type: "checkbox", name: k, value: "yes" }), el("span", {}, w))),
      el(
        "p",
        { class: "soft", id: "fbc" },
        "Krysser du ikke av, er du anonym. Krysser du av, bekrefter du med GitHub-kontoen din etterpå, slik at ingen kan bruke navnet til en annen. Det som er publisert på GitHub, er offentlig og kan i praksis ikke trekkes helt tilbake.",
      ),
    ),
    el("input", { type: "text", name: "website", tabindex: -1, autocomplete: "off", "aria-hidden": "true", class: "trap" }),
    el("div", { class: "acts" }, el("button", { type: "submit", class: "pri" }, "Send inn")),
    res,
  );
  D.replaceChildren(
    el(
      "header",
      {},
      el("h2", { id: "fbh" }, REPORT()),
      el("button", { type: "button", class: "btn", onclick: () => D.close() }, "Lukk"),
    ),
    el("div", { class: "omb" }, form),
  );
  D.setAttribute("aria-labelledby", "fbh");
  D.showModal();
  sync();
  $("fbm").focus();
}
for (const i of ["omd", "fbd"])
  $(i).addEventListener("click", (e) => {
    if (e.target === $(i)) $(i).close();
  });
/* ---- Power across the border: what each link carries now, the last week and every month since the first in the file. Out is blue, in is orange. ---- */
const KAP = () => LAG.kabel?.links || [],
  kTime = () => {
    const d = new Date(LAG.kabel.t);
    return d
      .toLocaleString(LOC, { timeZone: "Europe/Oslo", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" })
      .replace(" kl. ", " kl. ");
  },
  // Beside each figure on the map: the hour it was measured, and the day too when that was not today
  kAt = () => {
    const d = new Date(LAG.kabel.t),
      of = (x, o) => x.toLocaleString(LOC, { timeZone: "Europe/Oslo", ...o }),
      day = { day: "numeric", month: "short" };
    return (of(d, day) === of(new Date(), day) ? "" : of(d, day) + " ") + "kl. " + of(d, { hour: "2-digit", minute: "2-digit" });
  },
  kDir = (v) => (Math.abs(v) < 1 ? "står stille" : v > 0 ? "ut av Norge" : "inn til Norge"),
  kCol = (v) => (Math.abs(v) < 1 ? C.mute : v > 0 ? C.accent : C.svc),
  kY0 = () => +LAG.kabel.m0.slice(0, 4), // the year the months begin with
  sumY = (l, y, j) => l.m.slice((y - kY0()) * 12, (y - kY0()) * 12 + 12).reduce((n, x) => n + (x ? x[j] : 0), 0),
  kNow = () => S.t >= TODAY - 3 && !playing,
  kMon = () => {
    const d = new Date(T0 + S.t * 864e5);
    return (d.getUTCFullYear() - kY0()) * 12 + d.getUTCMonth();
  };
/* The mean flow in MW at the time the page stands on: the newest measurement today, else that month */
function kVal(l) {
  if (kNow() && l.now == null) return null;
  if (kNow()) return { v: l.now, w: nf(Math.abs(l.now)) + " MW" + (Math.abs(l.now) < 1 ? "" : l.now > 0 ? " ut" : " inn") };
  const i = kMon(),
    m = l.m[i];
  if (!m) return null;
  const net = m[0] - m[1],
    days = new Date(Date.UTC(kY0(), i + 1, 0)).getUTCDate();
  return { v: (net * 1000) / days / 24, w: nf(Math.abs(net), Math.abs(net) < 10 ? 1 : 0) + " GWh " + (net >= 0 ? "ut" : "inn") };
}
/* Who measured the flow. There are two sources, and the file says which one it is from. The other can have less than a whole year, and then says since when. */
const KBY = ["Energy-Charts, Fraunhofer ISE", "https://www.energy-charts.info/charts/power/chart.htm?c=NO"],
  kSince = () => (LAG.kabel?.since ? "siden " + say(num(LAG.kabel.since)) : ""),
  kFrom = () => kSince() || "siden " + kY0();
/* The months of a year that were not measured whole, between the first and the last that were. A sum for the year is without them, and says so. */
function kHole(l, y) {
  const a = l.m.findIndex(Boolean),
    b = l.m.findLastIndex(Boolean),
    L = M.filter((_, i) => {
      const j = (y - kY0()) * 12 + i;
      return j > a && j < b && !l.m[j];
    });
  return L.length ? ", uten " + L.join(", ") : "";
}
function kLoad(raw) {
  if (!/^\d{4}-01$/.test(raw.m0 || "")) throw new Error("no first month"); // months that no one can date are not shown
  LAG.kabel.m0 = raw.m0;
  LAG.kabel.by = raw.by || KBY;
  LAG.kabel.since = raw.since || null;
  LAG.kabel.t = raw.t;
  LAG.kabel.h0 = raw.h0;
  LAG.kabel.links = raw.links;
  const L = [];
  for (const l of raw.links) {
    const o = { k: "kabel", kab: l, name: l.name + ", " + l.land };
    l.pts = l.p.map((p) => {
      const q = [];
      for (let i = 0; i < p.length; i += 2) q.push([p[i], p[i + 1]]);
      if (q.length < 3) return q;
      const out3 = [];
      for (let i = 0; i < q.length - 1; i++) {
        const a = q[Math.max(0, i - 1)],
          b = q[i],
          c = q[i + 1],
          d = q[Math.min(q.length - 1, i + 2)];
        for (let j = 0; j < 10; j++) {
          const t = j / 10,
            t2 = t * t,
            t3 = t2 * t;
          out3.push(
            [0, 1].map(
              (z) =>
                0.5 *
                (2 * b[z] + (c[z] - a[z]) * t + (2 * a[z] - 5 * b[z] + 4 * c[z] - d[z]) * t2 + (3 * b[z] - a[z] - 3 * c[z] + d[z]) * t3),
            ),
          );
        }
      }
      out3.push(q.at(-1));
      return out3;
    });
    for (const p of l.pts)
      p.forEach((q, i) => {
        if (p.length < 4 || i % 2 === 0) L.push({ ...o, x: q[0], y: q[1], q: 7 });
      });
  }
  return L;
}
let kabMoves = false;
function drawKabel(c, rect, now, taken) {
  const X2 = (x) => c.x + x * c.k,
    Y2 = (y) => c.y - y * c.k;
  g.save();
  g.setTransform(DPR, 0, 0, DPR, 0, 0);
  g.beginPath();
  g.rect(...rect);
  g.clip();
  g.lineCap = g.lineJoin = "round";
  for (const l of KAP()) {
    const z = kVal(l),
      v = z?.v || 0,
      many2 = l.pts.length > 1,
      w = z ? 1.6 + Math.sqrt(Math.abs(v)) / 6.2 / (many2 ? 1.7 : 1) : 1,
      col = z ? kCol(v) : C.mute,
      on = osel?.kab === l;
    for (const P of l.pts) {
      const Q = P.map(([x, y]) => [X2(x), Y2(y)]),
        path = () => {
          g.beginPath();
          Q.forEach((q, i) => (i ? g.lineTo(...q) : g.moveTo(...q)));
        };
      g.strokeStyle = C.stage;
      g.globalAlpha = 0.75;
      g.lineWidth = w + 3.5;
      path();
      g.stroke();
      if (on) {
        g.strokeStyle = C.ink;
        g.globalAlpha = 1;
        g.lineWidth = w + 3;
        path();
        g.stroke();
      }
      g.strokeStyle = col;
      g.globalAlpha = z ? 0.62 : 0.35;
      g.lineWidth = w;
      if (!z) g.setLineDash([3, 6]);
      path();
      g.stroke();
      g.setLineDash([]);
      g.globalAlpha = 1;
      if (z && Math.abs(v) >= 1) {
        const seg = [0];
        for (let i = 1; i < Q.length; i++) seg.push(seg[i - 1] + Math.hypot(Q[i][0] - Q[i - 1][0], Q[i][1] - Q[i - 1][1]));
        const len = seg.at(-1),
          gap = Math.max(16, Math.min(26, len / 3)),
          sp = calm ? 0 : 8 + (Math.abs(v) / l.cap[v > 0 ? 0 : 1]) * 34,
          off = ((now / 1000) * sp) % gap,
          r = Math.max(1.7, Math.min(3.4, w * 0.36));
        g.fillStyle = C.shine;
        for (let d = off; d < len; d += gap) {
          const D = v > 0 ? d : len - d;
          let i = 1;
          while (i < seg.length - 1 && seg[i] < D) i++;
          const f = (D - seg[i - 1]) / (seg[i] - seg[i - 1] || 1),
            x = Q[i - 1][0] + (Q[i][0] - Q[i - 1][0]) * f,
            y = Q[i - 1][1] + (Q[i][1] - Q[i - 1][1]) * f,
            a = Math.atan2(Q[i][1] - Q[i - 1][1], Q[i][0] - Q[i - 1][0]) + (v > 0 ? 0 : Math.PI);
          g.beginPath();
          g.moveTo(x + r * 1.5 * Math.cos(a), y + r * 1.5 * Math.sin(a));
          g.lineTo(x + r * Math.cos(a + 2.4), y + r * Math.sin(a + 2.4));
          g.lineTo(x + r * Math.cos(a - 2.4), y + r * Math.sin(a - 2.4));
          g.fill();
        }
      }
    }
    g.fillStyle = col;
    for (const P of l.pts) {
      const e = P.at(-1);
      g.beginPath();
      g.arc(X2(e[0]), Y2(e[1]), 4, 0, 7);
      g.fill();
    }
  }
  const put = [];
  for (const l of KAP()) {
    const z = kVal(l),
      many2 = l.pts.length > 1,
      e = l.pts[many2 ? 1 : 0].at(-1),
      v = z?.v || 0,
      sd = { gb: 0, nl: -1 }[l.id] ?? 1,
      al = sd < 0 ? "right" : sd ? undefined : "center",
      tw = 96;
    let x = X2(e[0]) + sd * 11,
      y = Y2(e[1]) + (sd ? 0 : W < 700 ? -28 : 19);
    x =
      sd > 0
        ? clamp(x, rect[0] + 6, rect[0] + rect[2] - tw - (W < 700 ? 0 : 20))
        : sd < 0
          ? clamp(x, rect[0] + tw, rect[0] + rect[2])
          : clamp(x, rect[0] + tw / 2, rect[0] + rect[2] - tw / 2);
    y = clamp(y, rect[1] + 96, rect[1] + rect[3] - 70);
    // Two cables that both end below the picture would have their figures in the same place
    for (const [a, b, s] of put) if (s === sd && Math.abs(a - x) < 84 && Math.abs(b - y) < 46) x = a + (sd < 0 ? -84 : 84);
    put.push([x, y, sd]);
    taken.push([x + sd * 46, y + 12, 56, 28]);
    write(l.land, x, y, { al, z: 13, b: 1, halo: C.stage });
    write(z ? z.w : "Ingen tall", x, y + 16, {
      al,
      z: 12,
      b: 1,
      halo: C.stage,
      c: z && Math.abs(v) >= 1 ? (v > 0 ? "accent" : "svc") : undefined,
    });
    if (z && kNow()) write(kAt(), x, y + 31, { al, z: 12, halo: C.stage });
  }
  g.restore();
  kabMoves = !calm;
}
/* Bars for each month, or a line for each hour: up is out of the country, down is in */
function kBars(V, lab, every, un, h = 118) {
  const n = "http://www.w3.org/2000/svg",
    W = 300,
    mid = [0, 0];
  V.forEach((v) => {
    if (v) mid[v > 0 ? 0 : 1] = Math.max(mid[v > 0 ? 0 : 1], Math.abs(v));
  });
  const k = (h - 24) / (mid[0] + mid[1] || 1),
    y0 = 6 + mid[0] * k,
    w = W / V.length,
    e = (t, a, x) => {
      const q = document.createElementNS(n, t);
      for (const i in a) q.setAttribute(i, a[i]);
      if (x != null) q.textContent = x;
      return q;
    },
    s = e("svg", { viewBox: "0 0 " + W + " " + h, class: "kbr", role: "img", "aria-label": lab });
  V.forEach((v, i) => {
    if (v == null) return;
    const r = e("rect", {
      x: i * w,
      y: v > 0 ? y0 - v * k : y0,
      width: Math.max(0.5, w - (w > 3 ? 0.8 : 0.15)),
      height: Math.max(0.4, Math.abs(v) * k),
      class: v > 0 ? "ut" : "inn",
    });
    r.append(e("title", {}, un(i, v)));
    s.append(r);
  });
  s.append(e("line", { x1: 0, x2: W, y1: y0, y2: y0, class: "ax" }));
  for (let i = 0; i < V.length; i++) {
    const t = every(i);
    if (t) s.append(e("text", { x: Math.min(W - 14, i * w + 1), y: h - 3 }, t));
  }
  return s;
}
function kBody(l) {
  const Y = [...Array(Math.ceil(l.m.length / 12)).keys()].map((i) => kY0() + i).filter((y) => sumY(l, y, 0) + sumY(l, y, 1) > 0.5),
    k5 = (a, b) => el("li", {}, el("span", { class: "soft" }, a + ": "), b),
    tw = (x) => nf(x / 1000, x < 10000 ? 1 : 0) + " TWh",
    y0 = Y[0],
    V = l.m.slice((y0 - kY0()) * 12).map((m) => (m ? m[0] - m[1] : null)),
    h0 = new Date(LAG.kabel.h0),
    hr = (i) => new Date(+h0 + i * 36e5),
    HF = (d) => d.toLocaleString(LOC, { timeZone: "Europe/Oslo", weekday: "short", day: "numeric", month: "short", hour: "2-digit" }),
    pc = Math.round((Math.abs(l.now) / l.cap[l.now > 0 ? 0 : 1]) * 100),
    leg = () => el("p", { class: "klg" }, el("i", { class: "ut" }), "Ut av Norge", el("i", { class: "inn" }), "Inn til Norge");
  return [
    el("p", { class: "soft" }, "Strøm til og fra " + asShown(l.land)),
    el("h2", {}, l.name),
    el(
      "p",
      { class: "kno", style: "--c:var(--" + (l.now > 0 ? "accent" : "svc") + ")" },
      el("b", {}, l.now == null ? "Ikke målt" : nf(Math.abs(l.now)) + " MW"),
      el(
        "span",
        {},
        l.now == null
          ? "Kilden har ikke tall for akkurat nå"
          : kDir(l.now) +
              (Math.abs(l.now) < 1 ? "" : ", " + pc + " % av det " + (l.pts.length > 1 ? "linjene" : "forbindelsen") + " kan ta"),
      ),
    ),
    el("p", { class: "soft" }, "Sist målt " + kTime() + ". Tallet oppdateres ikke av seg selv."),
    el("h3", {}, "Siste sju døgn, time for time"),
    kBars(
      l.h,
      "Flyten hver time de siste sju døgnene",
      (i) =>
        hr(i).getUTCHours() === 23 && i > 4 && i < 160 ? hr(i + 1).toLocaleString(LOC, { timeZone: "Europe/Oslo", weekday: "short" }) : "",
      (i, v) => HF(hr(i)) + ": " + nf(Math.abs(v)) + " MW" + (v > 0 ? " ut" : v < 0 ? " inn" : ""),
    ),
    leg(),
    el("h3", {}, "Hver måned " + (kSince() || "siden " + y0)),
    kBars(
      V,
      "Netto ut eller inn hver måned " + (kSince() || "siden " + y0),
      (i) => (i % (12 * Math.max(1, Math.ceil(Y.length / 6))) === 0 ? String(y0 + i / 12) : ""),
      (i, v) => M[i % 12] + " " + (y0 + Math.floor(i / 12)) + ": " + nf(Math.abs(v)) + " GWh netto " + (v > 0 ? "ut" : "inn"),
    ),
    el("h3", {}, "År for år"),
    el(
      "table",
      { class: "kty" },
      el(
        "thead",
        {},
        el(
          "tr",
          {},
          ["År", "Ut", "Inn", "Netto"].map((w) => el("th", {}, w)),
        ),
      ),
      el(
        "tbody",
        {},
        [...Y].reverse().map((y) => {
          const a = sumY(l, y, 0),
            b = sumY(l, y, 1);
          return el(
            "tr",
            {},
            el(
              "td",
              {},
              y +
                (LAG.kabel.since?.startsWith(y + "-") ? ", fra " + say(num(LAG.kabel.since)).replace(" " + y, "") : "") +
                (y === new Date(LAG.kabel.t).getFullYear()
                  ? ", til " + new Date(LAG.kabel.t).toLocaleDateString(LOC, { timeZone: "Europe/Oslo", day: "numeric", month: "long" })
                  : "") +
                kHole(l, y),
            ),
            el("td", {}, tw(a)),
            el("td", {}, tw(b)),
            el("td", {}, (a >= b ? "" : "−") + tw(Math.abs(a - b))),
          );
        }),
      ),
    ),
    el(
      "div",
      { class: "aih" },
      kib(
        "KI har lest opplysningene om forbindelsen i kildene under. Målingene er kildens egne.",
        ...madeBy("lag-kabel.json links", "28. desember 2026"),
      ),
      el("h3", {}, "Forbindelsen"),
    ),
    el(
      "ul",
      {},
      k5("Slags", l.what),
      k5("Fra og til", l.from + " – " + l.to),
      l.yr ? k5("I drift siden", l.yr) : null,
      k5(
        l.cap[0] === l.cap[1] ? "Kan ta" : "Kan ta, ut og inn",
        l.cap[0] === l.cap[1] ? nf(l.cap[0]) + " MW" : nf(l.cap[0]) + " og " + nf(l.cap[1]) + " MW",
      ),
      k5("Mest " + (kSince() || "siste år"), nf(l.top[0]) + " MW ut, " + nf(l.top[1]) + " MW inn"),
      k5("Retning " + (kSince() || "siste år"), "ut " + l.ut + " % av tiden, inn " + l.inn + " %"),
      l.av
        ? k5(
            "Tilgjengelig for handel" + (l.av_y ? " i " + l.av_y : ""),
            l.av[0] === l.av[1] ? l.av[0] + " % av kapasiteten" : l.av[0] + " % ut, " + l.av[1] + " % inn",
          )
        : null,
    ),
    l.note ? el("p", {}, l.note) : null,
    el(
      "div",
      { class: "acts" },
      out(LAG.kabel.by[1], LAG.kabel.by[0] + " (målt flyt)"),
      LAG.kabel.by[0] === "Statnett"
        ? null
        : out("https://www.statnett.no/for-aktorer-i-kraftbransjen/tall-og-data-fra-kraftsystemet/", "Statnett, akkurat nå"),
      ...l.src.map((s) => out(s[1], s[0])),
    ),
    el(
      "p",
      { class: "soft" },
      (LAG.kabel.by[0] === KBY[0]
        ? "Flyten er målt hvert kvarter og samlet av Fraunhofer ISE fra ENTSO-E."
        : "Flyten er målt av " + LAG.kabel.by[0] + ".") + " Den kan avvike litt fra SSBs årstall. Linjen på kartet er forenklet.",
    ),
  ].filter(Boolean);
}
/* What a power line is, where the reader presses one */
const gridAt = (c, x, y) => {
    const L = LAG.grid?.L;
    if (!S.over.has("grid") || !L?.length) return null;
    const mx = (x - c.x) / c.k,
      my = (c.y - y) / c.k,
      lim = 6 / c.k;
    let m = null,
      b = lim * lim;
    for (const o of L)
      for (const P of o.q2 || [])
        for (let i = 2; i < P.length; i += 2) {
          const x1 = P[i - 2],
            y1 = P[i - 1],
            dx = P[i] - x1,
            dy = P[i + 1] - y1,
            t = clamp(((mx - x1) * dx + (my - y1) * dy) / (dx * dx + dy * dy || 1), 0, 1),
            d = (mx - x1 - t * dx) ** 2 + (my - y1 - t * dy) ** 2;
          if (d < b) {
            b = d;
            m = o;
          }
        }
    return m
      ? {
          ...m,
          k: "grid",
          name: (m.sea ? "Sjøkabel" : "Kraftlinje") + (m.kv ? ", " + nf(m.kv) + " kV" : ""),
          x: mx,
          y: my,
          q: 3,
          facts: [
            ["Slags", m.sea ? "Kabel i sjøen" : "Luftlinje"],
            ["Spenning", m.kv ? nf(m.kv) + " kV" : "Ikke oppgitt"],
            [
              "Del av nettet",
              m.kv >= 220
                ? "Transmisjonsnettet, hovedveiene for strøm i Norge"
                : "Regionalnettet, som knytter hovedveiene til byer, industri og kraftverk",
            ],
          ],
        }
      : null;
  },
  kDelta = (l) => {
    const P = [l[0], l[1]];
    for (let i = 2; i < l.length; i += 2) P.push(P[i - 2] + l[i], P[i - 1] + l[i + 1]);
    return P;
  };
OVER.find((g) => g[1].some((l) => l[0] === "grid"))[1].splice(
  OVER.find((g) => g[1].some((l) => l[0] === "grid"))[1].findIndex((l) => l[0] === "grid"),
  0,
  [
    "kabel",
    "Import og eksport av strøm",
    KBY,
    () => {
      const L = KAP();
      if (!L.length) return "Henter tallene …";
      const n = L.reduce((a, l) => a + (l.now || 0), 0);
      return (
        "Målt " +
        kTime() +
        ": Norge " +
        (n >= 0 ? "sender ut " : "tar inn ") +
        nf(Math.abs(n)) +
        " MW til sammen. Blått er ut, oransje er inn. Trykk på en kabel for uke, måneder og år. Tidslinjen viser hver måned " +
        kFrom() +
        "."
      );
    },
    [],
  ],
);
lagOrder.push("kabel");
const kLeg = () => {
  const d = new Date(LAG.kabel?.t || 0),
    w = !LAG.kabel?.t
      ? ""
      : kNow()
        ? d.toLocaleString(LOC, { timeZone: "Europe/Oslo", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })
        : ((m) => M[(m + 1200) % 12] + " " + (kY0() + Math.floor(m / 12)))(kMon());
  return [
    [C.accent, "Strøm ut, " + w],
    [C.svc, "Strøm inn"],
  ];
};
const isDark = () => {
  const t = document.documentElement.dataset.theme;
  return t ? t === "dark" : matchMedia("(prefers-color-scheme:dark)").matches;
};
function setDay() {
  if (store.theme && document.documentElement.dataset.theme !== store.theme) document.documentElement.dataset.theme = store.theme;
  const d = isDark(),
    b = $("dn");
  if (!b) return;
  b.replaceChildren(ico(d ? "sun" : "moon", 17));
  b.title = d ? "Bytt til lys visning" : "Bytt til mørk visning";
  b.setAttribute("aria-label", b.title);
}
(async () => {
  let lost = false; // a file that did not come: what depends on it is missing, and the reader is told
  const gone = (e) => ((lost ||= !e?.answered), null); // one the build has not made is told of elsewhere (om.json)
  const sixFile = askFile("six.json"),
    aboutFile = askFile("om.json").catch(gone),
    komFile = askFile("kom.json"),
    orgFile = askFile("org.json");
  for (const f of [sixFile, komFile, orgFile]) f.catch(() => {}); // each is waited for below, where a file that did not come is told of
  try {
    DATA = await askFile("data.json", (n) => ($("lt").textContent = "Henter dataene … " + nf(n / 1e6, 1) + " MB"));
  } catch {
    $("lt").textContent = "Dataene kom ikke fram. Last siden på nytt.";
    $("app").style.display = "none"; // nothing in it works, so nothing in it can be reached by the keyboard either
    return;
  }
  ABOUT = await aboutFile;
  if (ABOUT?.law_read_to) setToday(ABOUT.law_read_to);
  dropLags();
  [WHEN, MIXED] = madeBy("data.json services", WHEN, MIXED);
  DEP = DATA.dep;
  CLOCK.money = DATA.money.years.map(String);
  [QS, GMAP, ASET, ASRT].forEach(fillYears);
  // The administration view is shown only when the build has the occupations, and then it stands under Forvaltningen.
  U = surfaces().filter((u) => u.id !== "administrasjon" || u.rows.length);
  if (U.some((u) => u.id === "administrasjon")) {
    NAV.find((n) => n[0] === "Forvaltningen")[1].push("administrasjon");
    PARTI.administrasjon = ["Administrasjon", "sheet"];
    PART.administrasjon = "Administrasjon";
  }
  U.push(kommuneSurface());
  try {
    await loadOil();
    oilSurface();
  } catch (e) {
    gone(e);
  }
  try {
    SIX = await sixFile;
    await readSol();
    await addSolutions();
    U.push(...sixSurfaces());
    addForms();
    if (!hasJourney())
      NAV.splice(
        NAV.findIndex((n) => n[0] === "Borgerreisen"),
        1,
      );
    moreViews();
    addRoles();
    KOM = await komFile;
    addAspects();
    if (store.lock && KS.rows.some((r) => r.id === "k" + store.lock)) {
      CTX.place = store.lock;
      HOME = "k" + store.lock;
    } else delete store.lock;
    ORG = await orgFile;
    let b2 = null;
    try {
      b2 = await getF("bydel2.json");
    } catch {}
    moreMeas(b2);
    anaMeas();
    await addKrav();
    addBills();
    addWho();
    addAlts();
    if (ABOUT?.missing?.some((m) => m.file === "forenkling.json")) for (const n of NAV) n[1] = n[1].filter((id) => id !== EASY);
    if (ABOUT?.missing?.some((m) => m.file === "landet.json")) for (const n of NAV) n[1] = n[1].filter((id) => id !== LAND);
    if (store.lock) await putMin(store.lock);
    else if (store.last?.Kommune === "min") await readyMin();
  } catch (e) {
    console.error(e);
    lost = true;
  }
  for (const x of U) if (x.id !== "tvillingen" && x.from === Y10) x.from = YA;
  $("top").append(
    el("button", { type: "button", id: "mny", popovertarget: "navm" }, ico("menu", 17), "Meny"),
    ...NAV.map(([w]) =>
      el(
        "button",
        {
          type: "button",
          "data-u": w,
          onclick: (e) => {
            if (e.currentTarget.hasAttribute("aria-current") && FG[w] && !IMPS.includes(partOf(A.id))) return navPop(e.currentTarget);
            navGo(w);
          },
        },
        w,
      ),
    ),
    el("span"),
    el(
      "div",
      { class: "tr" },
      el("button", { type: "button", id: "topq", title: "Søk", "aria-label": "Søk", onclick: toSearch }, ico("find", 18)),
      el(
        "button",
        {
          type: "button",
          id: "fbb",
          class: window.testPeriod ? "big" : null,
          title: "Meld fra om feil eller forslag",
          onclick: () => feedback(),
        },
        ico("say", window.testPeriod ? 22 : 17),
        el("span", {}, REPORT()),
      ),
      el(
        "button",
        { type: "button", id: "omb", title: "Om prosjektet, dataene og kontakt", onclick: () => omOpen() },
        ico("info", 17),
        el("span", {}, "Om"),
      ),
      langLink(),
      el("button", {
        type: "button",
        id: "dn",
        onclick: () => {
          store.theme = isDark() ? "light" : "dark";
          setDay();
          keep();
        },
      }),
    ),
  );
  new ResizeObserver(navFit).observe($("top"));
  $("navm").onbeforetoggle = (e) => e.newState === "open" && menuFill();
  $("navm").ontoggle = (e) => e.newState === "open" && menuPlace();
  // A press outside a window closes it, as people expect on a phone; not where something may have been written in it.
  let outside = false;
  const off = (e) => {
    const r = $("dlg").getBoundingClientRect();
    return e.target === $("dlg") && (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom);
  };
  $("dlg").addEventListener("pointerdown", (e) => (outside = off(e)));
  $("dlg").addEventListener("click", (e) => outside && off(e) && !$("dlg").querySelector("form,textarea") && $("dlg").close());
  $("betam").onclick = () => omOpen();
  setDay();
  HOME = KS.rows.some((r) => r.id === store.home) ? store.home : "";
  if (store.tid) openTime(true);
  $("app").classList.remove("norail");
  paint();
  for (const c of [pic, ln])
    try {
      fit.observe(c, { box: "device-pixel-content-box" });
    } catch {
      fit.observe(c); // Safari does not have it
    }
  // A part of the page is a script, and may be left without an answer too, or be long on its way: the page is shown, and says that it waits. What is still coming is not called lost.
  const late = await Promise.race([route().then(() => false), new Promise((r) => setTimeout(() => r(true), 2 * GIVEUP))]);
  $("load").remove();
  if (lost) sayLost();
  else if (late) toast("Noe er fortsatt på vei. Det vises når det kommer.");
  addEventListener("hashchange", route);
  overStart();
  new MutationObserver(() => {
    setDay();
    paint();
  }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  matchMedia("(prefers-color-scheme:dark)").addEventListener("change", () => {
    setDay();
    paint();
  });
})();
