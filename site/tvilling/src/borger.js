/* ---- Borgerreisen: the life events as a surface of their own, from the cradle to the grave. The picture is the river of a life (liv-elv.js), and the table has one row for each
   event with all that is known of it: how many, what it takes, what it rests on, and the way to a proposal and a prototype. ---- */
const BKIND = {
    barn: ["Barn og familie", "sol"],
    skole: ["Skole og utdanning", "form"],
    helse: ["Helse og omsorg", "guide"],
    hus: ["Bolig", "svc"],
    jobb: ["Arbeid og penger", "law"],
    par: ["Samliv", "reg"],
    fane: ["Samfunn", "in"],
    lys: ["Dødsfall", "mute"],
  },
  PHC = ["reg", "sol", "form", "guide", "in", "law", "svc"]; // a colour for each part of life
function lifeSurface() {
  const ev = (r) => evFlow(r.liv),
    one = (r) => burden(r.liv),
    all = (r) => burden(r.liv, 1),
    n = (r) => evN(r.e),
    yr = (k) => (r) => (n(r) ? all(r)[k] * n(r) : null),
    ab = (v) => (r) => (v(r) == null ? "–" : about(v(r))),
    num = (h, g, v, o = {}) => ({ h, g, n: 1, v, f: (r) => (v(r) == null ? "–" : nf(v(r))), ...o }),
    many = (h, g, v, o = {}) => ({ h, g, n: 1, v, f: ab(v), ...o }),
    most = "Det KI mener de fleste må gjøre, ganget med det siste tallet fra SSB. Følger ikke tidslinjen.";
  return {
    id: "borgerreisen",
    name: "Borgerreisen",
    title: "Hva går vi gjennom fra vugge til grav?",
    about:
      nf(LIV.length) +
      " livshendelser, hvem man møter når de skjer, og hva som kan bli enklere. Digdir arbeider med " +
      nf(LIV.filter((e) => e.d).length) +
      ". KI har valgt resten, og de er ikke validert.",
    src: "SSB for hvor mange, Digdir for de prioriterte livshendelsene, og lovene og tjenestene i tvillingen.",
    cats: 1,
    notime: 1,
    noDep: 1,
    from: YA,
    to: TODAY,
    min: YA,
    max: TODAY,
    rows: LIV.map((e, i) => {
      const k = evKind(e),
        kk = phasesOf(e);
      return {
        id: "liv" + i,
        name: e.w,
        liv: i,
        e,
        theme: BKIND[k][0],
        kind: phaseOf(e),
        kk,
        color: PHC[phaseOf(e)],
        dep: -1,
        hits: [],
        changed: null,
        still: 1,
        size: e.s.length,
        ai: 1,
        links: [null, null], // SSB's article on how many is a source, and stands with the figure: it is not where the reader should go
      };
    }),
    kinds: SEG.map((s, i) => [s[0], PHC[i]]),
    kindLabel: "Livsfase",
    group: (r) => r.theme,
    area: () => "",
    kpis: (rows) => {
      const L = rows.filter((r) => n(r)),
        top = (f) => L.toSorted((a, b) => f(b) - f(a))[0],
        T = top(yr("sum")),
        G = rows.filter((r) => evGrow(r.e) != null).toSorted((a, b) => evGrow(b.e) - evGrow(a.e))[0];
      return [
        [nf(rows.length), "livshendelser i utvalget", null, "sol"],
        T
          ? [
              about(yr("sum")(T)),
              "steg i året har alle til sammen " +
                (T.e.id === "dod" ? "ved " : "når de ") +
                low(T.name) +
                ". Det er flest av de " +
                nf(L.length) +
                " hendelsene med tall, slik KI teller: det KI mener de fleste må gjøre, ganget med SSBs tall",
              null,
              "form",
            ]
          : null,
        G
          ? [
              sg(evGrow(G.e)) + " %",
              // Where it is those who are in it that are counted, and not those who come, the event's own verb would say too much
              (distOf(G.e) ? low(G.name) + ", fram til " : "flere " + USEW[useV(G.e).id] + " i ") +
                inTime() +
                ", hvis det er like vanlig på hver alder som i dag. Det vokser mest",
              null,
              "guide",
            ]
          : null,
      ].filter(Boolean);
    },
    cols: [
      num("Alder", "Demografi", (r) => Math.round(r.e.a), { tip: "Der hendelsen står i bildet.", wd: 88 }),
      {
        h: "Livsfase",
        g: "Demografi",
        role: "kind",
        ki: 2,
        v: (r) => SEG[r.kind][0],
        tip: "Fasen der hendelsen står i bildet. Filteret tar også med de andre fasene der den er vanlig. KI har valgt fasene.",
        wd: 158,
      },
      {
        h: "Valgt av",
        v: (r) => (r.e.d ? "Digdir" : "KI, ikke validert"),
        ki: 2,
        tip: "Digdir har en liste over livshendelser de arbeider med. KI har valgt resten.",
        wd: 146,
      },
      { h: "Tema", v: (r) => r.theme, wd: 158 },
      many("I året, siste tall", "Demografi", n, {
        tip: "Det siste tallet fra SSB, også når tidslinjen står på et senere år. Hva som er talt, og hvilket år, står i «Kilde og år». Strek betyr at vi ikke har funnet tall.",
        wd: 158,
      }),
      {
        h: "Kilde og år",
        g: "Demografi",
        v: (r) => (cntOf(r.e) ? cntWords(r.e) + ". " + cntOf(r.e)[2] : null),
        tip: "Hva SSB har talt, året det gjelder, og tabellen. Noen er mennesker, andre er for eksempel skilsmisser eller boligsalg.",
        wd: 260,
      },
      {
        ...num("Opplevd siste år", "Demografi", (r) => negOf(r.e)?.[0] ?? null),
        f: (r) => (negOf(r.e) ? nf(negOf(r.e)[0]) + " %" : "–"),
        tip: "Andelen voksne som sier at det skjedde dem siste 12 måneder. SSB spurte om tolv hendelser i " + LIFE.negy + ".",
        wd: 138,
      },
      num("Byrde for én", "Tjenester", (r) => one(r).sum, {
        ki: 2,
        tip: "KIs telling av hva tjenestene ber om, på det meste: skjemaer, koordineringer, det man oppgir på nytt og det som sjekkes dobbelt, lagt sammen. De fire står hver for seg i egne kolonner.",
        wd: 146,
      }),
      { h: "Forslaget", g: "Forenkling", ki: 2, v: (r) => fixAt(r.liv)[0], go: (r) => lifeGo("a" + r.liv), wd: 272 },
      {
        h: "Prototype",
        g: "Forenkling",
        v: (r) => (FULL[r.e.id] ? "Prøv den fulle" : "Prøv"),
        go: (r) => protoOpen(r.liv),
        wd: 152,
      },
      num("Skjemaer", "Tjenester", (r) => one(r).forms, { ki: 2, tip: "Søknader og meldinger for én person, på det meste.", wd: 112 }),
      num("Organer", "Tjenester", (r) => one(r).co + 1, { ki: 2, wd: 104 }),
      num("Oppgis på nytt", "Tjenester", (r) => one(r).again, {
        ki: 2,
        tip: "Ganger man må gi den samme opplysningen igjen, på det meste.",
        wd: 138,
      }),
      num("Sjekkes dobbelt", "Tjenester", (r) => one(r).twice, {
        ki: 2,
        tip: "Ganger enda et organ sjekker det samme, på det meste.",
        wd: 142,
      }),
      many("Byrde i året", "Tjenester", yr("sum"), { ki: 2, tip: most, wd: 128 }),
      many("Timer i året", "Tjenester", (r) => (n(r) && formMin() ? (all(r).forms * formMin() * n(r)) / 60 : null), {
        ki: 2,
        tip: most + " Tiden er medianen per skjema i Oppgaveregisteret, som gjelder bedrifter.",
        wd: 126,
      }),
      {
        ...num("Om 30 år", "Demografi", (r) => evGrow(r.e)),
        u: "%",
        f: (r) => (evGrow(r.e) == null ? "–" : sg(evGrow(r.e)) + " %"),
        tip: "SSBs framskriving av folketallet, med samme bruk på hver alder som i dag. Dødsfall: " + deadFrom() + ".",
        wd: 112,
      },
      {
        h: "Lite fornøyd med livet",
        g: "Demografi",
        n: 1,
        u: "%",
        v: (r) => (QOL ? lkNow(LKE[r.e.id], "liv") : null),
        f: (r) => (QOL && lkNow(LKE[r.e.id], "liv") != null ? nf(lkNow(LKE[r.e.id], "liv")) + " %" : "–"),
        off: 1,
        star: 1,
        ki: 1,
        tip: "Blant dem SSB spør som ligner mest på dem i hendelsen. KI har koblet gruppen til hendelsen.",
        wd: 150,
      },
      num("Koordineringer", "Tjenester", (r) => one(r).co, { ki: 2, off: 1, wd: 140 }),
      many("I det nå", "Demografi", (r) => (r.e.id === "syk" ? null : evIn(r.e)), { off: 1, wd: 110 }),
      {
        h: "Blir i, år",
        g: "Demografi",
        n: 1,
        off: 1,
        v: (r) => evStay(r.e),
        f: (r) => (evStay(r.e) ? nf(evStay(r.e), 1) : "–"),
        tip: "De som er i det nå, delt på dem som begynner hvert år.",
        wd: 104,
      },
      { h: "Takt", g: "Demografi", off: 1, v: (r) => (n(r) ? takt(n(r)) : null), wd: 148 },
      many("Skjemaer i året", "Tjenester", yr("forms"), { ki: 2, off: 1, tip: most, wd: 142 }),
      many("Overleveringer i året", "Tjenester", (r) => handOvers(r.liv), {
        ki: 2,
        off: 1,
        tip: "Fra ett organ til det neste, på det meste.",
        wd: 176,
      }),
      many("Dobbeltsjekk i året", "Tjenester", yr("twice"), { ki: 2, off: 1, tip: most, wd: 164 }),
      num("Tjenester", "Tjenester", (r) => r.e.s.length, { ki: 2, off: 1, wd: 114 }),
      num("Lover og forskrifter", "Lover", (r) => ev(r).law.length, { ki: 2, off: 1, wd: 168 }),
      num("Feil funnet av KI", "Lover", (r) => ev(r).err.length, { ki: 1, off: 1, wd: 150 }),
    ],
    sort: 7, // the burden first: it is what the proposals and the prototypes are for
    views: [
      ...["liv", "pyr", "rom", "sky"].map((k) => [RSTYLE.find((x) => x[0] === k)[1], "reise", "", "life", k]),
      ...(QOL ? [["Livskvalitet", "qol", ""]] : []),
      ["Fordeling", "bars", "Hvor mange hendelser det er i hvert tema."],
      ["Grupper", "groups", "Hver prikk er en livshendelse."],
    ],
    facts: (r) =>
      [
        [REALH, realNow(r.liv)],
        ["Det jeg trenger", r.e.b.join(". ")],
        ["Hvor mange", cntSay(r.e)],
        negOf(r.e)
          ? [
              "Skjedde siste år",
              el(
                "span",
                {},
                NEGA.map((a, i) => (negOf(r.e)[i + 1] == null ? null : a + ": " + nf(negOf(r.e)[i + 1]) + " %"))
                  .filter(Boolean)
                  .join(", ") + ". ",
                out(NEGU, "SSB om hvor mange, " + LIFE.negy),
              ),
            ]
          : [],
        ["Forslaget", fixAt(r.liv)[0] + ". " + fixAt(r.liv)[1]],
        [
          "Organer",
          bodiesOf(ev(r))
            .map(([w]) => w)
            .join(", "),
        ],
        ["Klagen går til", ev(r).K.length ? klSay(ev(r)) : null],
      ].filter((f) => f[1]),
    lists: (r) => [
      ["Tjenester man møter", ev(r).K.map((k) => surf("tjenester").rows[k])],
      ["Mulige feil i reglene", ev(r).err.map((x) => RG.err0[x])],
    ],
    mark: [
      "KI har valgt de fleste hendelsene, koblet alle til tjenestene og talt",
      HOWB + " Hvor mange det gjelder, er SSBs tall.",
      LDAY,
      OPUS,
    ],
    actions: [
      {
        id: "digdir",
        name: (L) => nf(L.length) + " hendelser er prioritert av Digdir",
        rows: (r) => r.e.d,
        fact: (L) => L.map((r) => r.name).join(", ") + ".",
        read: "Her er det alt et arbeid på tvers. Forslagene våre kan prøves der først.",
        ask: "Se prototypen for hver av dem, og hvilke regler som bør avklares.",
      },
      {
        id: "vokser",
        name: (L) => nf(L.length) + " hendelser gjelder minst 20 % flere om 30 år",
        rows: (r) => evGrow(r.e) >= 20,
        fact: (L) =>
          L.map((r) => r.name + " (" + sg(evGrow(r.e)) + " %" + (distOf(r.e) ? "" : " flere " + USEW[useV(r.e).id]) + ")").join(", ") +
          ". Regnet som om det er like vanlig på hver alder som i dag.",
        read: "De som skal gi hjelpen, blir nesten ikke flere. Hvert steg som faller bort, teller mer.",
        ask: "Begynn med det personalet gjør to ganger.",
      },
      {
        id: "organer",
        name: (L) => nf(L.length) + " hendelser går gjennom minst fem organer",
        rows: (r) => one(r).co >= 4,
        fact: (L) => L.map((r) => r.name + " (" + nf(one(r).co + 1) + ")").join(", ") + ".",
        read: "Det er her det hjelper mest at ett organ svarer for alle.",
        ask: "Hvem kan ha ansvaret for at beskjeden når fram til de andre?",
      },
    ],
  };
}
const low = (w) => w[0].toLowerCase() + w.slice(1);
/* From the table to a card in the journey */
function lifeGo(id) {
  const k = A.views.findIndex((v) => v[1] === "reise");
  if (S.view !== k) {
    S.view = k;
    paint();
  }
  graph().then(() => ride(id));
}
