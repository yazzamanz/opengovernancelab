/* ---- The kommuner and the bydeler. The figure on the map is chosen at left, and the years of the timeline are the years that figure has. ---- */
const SSBt = (n) => ["SSB, tabell " + n, "https://www.ssb.no/statbank/table/" + n],
  HD = (k) => ["Helsedirektoratet", "https://statistikk.fhi.no/nokkel/" + k],
  KSS = ["Norsk klimaservicesenter", "https://klimaservicesenter.no/kss/klimaprofiler/kommunevise-klimaprofiler"];
const makeMeas = () =>
  [
    ["old", "Andel som er 80 år eller eldre", "%", 1, "SSBs framskriving, hovedalternativet. 2026 er registrert.", SSBt("14746")],
    ["people", "Endring i folketallet siden 2026", "%", 1, "SSBs framskriving, hovedalternativet.", SSBt("14746")],
    ["free_reserve", "Disposisjonsfond, andel av driftsinntektene", "%", 1, "Pengene kommunen har å gå på.", SSBt("12143")],
    [
      "net_operating_result",
      "Netto driftsresultat, andel av driftsinntektene",
      "%",
      1,
      "Under null betyr at kommunen brukte mer enn den fikk inn.",
      SSBt("12143"),
    ],
    ["net_loan_debt", "Netto lånegjeld, andel av driftsinntektene", "%", 0, "", SSBt("12143")],
    ["care", "Omsorg, kroner per innbygger", "kr", 0, "Hjemmetjenester, institusjon og aktivisering, netto.", SSBt("12367")],
    [
      "grant",
      bY("Rammetilskudd {Y}: endret i Stortinget, kroner per innbygger"),
      "kr",
      0,
      "Endringen fra forslaget til vedtatt budsjett.",
      [
        "Rundskriv H-3/26, vedlegg 1",
        "https://www.regjeringen.no/no/dokumenter/rundskriv-h-326-statsbudsjettet-for-2027-det-okonomiske-opplegget-for-kommuner-og-fylkeskommuner/id3198347/",
      ],
    ],
    [
      "fh-low-income-children",
      "Barn i familier med lav inntekt",
      "%",
      1,
      "Under 60 prosent av medianen i landet, tre år samlet.",
      HD("8kNzs8MeNNeJ5gk-p1j3dqxCt7HfwRqSsza0FgfXpnA"),
    ],
    [
      "fh-neet",
      "Unge som verken er i jobb eller utdanning",
      "%",
      1,
      "15–29 år. I små kommuner svinger tallet mye.",
      HD("AxRkSGHxtZ2lotKnKrFgytCPzQicw7TvsS60NYQzjmI"),
    ],
    [
      "fh-living-alone-75",
      "Eldre som bor alene",
      "%",
      1,
      "75 år og over. Å bo alene er ikke det samme som å være ensom.",
      HD("O-8MDGl8eJ346ybzlnQqnpczy1g4Jak-o2puzTt1vt0"),
    ],
    [
      "fh-loneliness",
      "Ungdommer som er mye plaget av ensomhet",
      "%",
      1,
      "Fra Ungdata, som kommunene ikke har hvert år.",
      HD("TJ2C40t6vUWQoE1Hkb6aCHgVxcKi_FIsx1kDkPGkplU"),
    ],
    [
      "climate-sea-level",
      "Havet stiger fram mot 2100",
      "cm",
      0,
      "Beregnet for høye utslipp. Usikkerheten er stor. Kommuner uten kyst har ikke tall.",
      KSS,
    ],
    ["climate-precipitation", "Økt nedbør over året, mot slutten av århundret", "%", 0, "Beregnet for høye utslipp.", KSS],
    [
      "ros",
      "Året for siste risiko- og sårbarhetsanalyse",
      "år",
      0,
      "Det kommunen svarte i DSBs siste undersøkelse.",
      ["DSB", "https://www.dsb.no/ros-og-beredskap/kommuner/kommuneundersokelsen/"],
    ],
    ["b-old", "Andel som er 80 år eller eldre", "%", 1, "", SSBt("10826")],
    ["b-small", "Andel som er 0–5 år", "%", 1, "", SSBt("10826")],
    ["b-school", "Andel som er 6–15 år", "%", 1, "", SSBt("10826")],
    ["b-people", "Endring i folketallet siden 2016", "%", 1, "Bydeler som fikk nye grenser etter 2016, har ikke tall.", SSBt("10826")],
  ]
    .concat([
      [
        "rt",
        bY("Rammetilskudd fra staten {Y}, kroner per innbygger"),
        "kr",
        0,
        "Penger kommunen får fra statsbudsjettet, slik Stortinget vedtok det.",
        [
          "Rundskriv H-3/26, vedlegg 1",
          "https://www.regjeringen.no/no/dokumenter/rundskriv-h-326-statsbudsjettet-for-2027-det-okonomiske-opplegget-for-kommuner-og-fylkeskommuner/id3198347/",
        ],
        "Penger",
      ],
      [
        "rtsum",
        bY("Rammetilskudd fra staten {Y}, millioner kroner"),
        "mill. kr",
        0,
        "Det staten har satt av til kommunen.",
        [
          "Rundskriv H-3/26, vedlegg 1",
          "https://www.regjeringen.no/no/dokumenter/rundskriv-h-326-statsbudsjettet-for-2027-det-okonomiske-opplegget-for-kommuner-og-fylkeskommuner/id3198347/",
        ],
        "Penger",
      ],
      [
        "adm",
        "Administrasjon, kroner per innbygger",
        "kr",
        0,
        "Netto driftsutgifter til administrasjon (KOSTRA-funksjon 120).",
        SSBt("12362"),
        "Penger",
      ],
      [
        "local",
        "Lokale forskrifter kunngjort, til og med året",
        "",
        0,
        "De vi har funnet i Norsk Lovtidend fra 2001. Noen kan være opphevet.",
        ["Lovdata, Norsk Lovtidend", "https://lovdata.no/register/lovtidend"],
        "Regler",
      ],
    ])
    .concat(
      DATA.geo.fn.map((f) => [
        "f" + f[0],
        f[1] + ", kroner per innbygger",
        "kr",
        0,
        "Netto driftsutgifter i året som står ved tallet.",
        SSBt("12367"),
        "Hva tjenestene koster",
      ]),
    )
    .map(([id, name, unit, dec, note, src, part]) => ({
      id,
      name,
      unit,
      dec,
      note,
      src,
      part: part || null,
      level: id.startsWith("b-") ? "b" : "k",
    }));
let KS = null,
  HOME = "";
const GEO = () => (A && A.measures ? A : KS);
const BUD = () =>
    el(
      "div",
      {},
      "Pengene: ",
      out("https://www.stortinget.no/no/Saker-og-publikasjoner/Vedtak/Vedtak/Sak/?did=40037577&p=200450", "Statsbudsjettet 2027"),
    ),
  FD = ["Fiskeridirektoratet", "https://portal.fiskeridir.no/portal/apps/sites/#/yggdrasil"],
  NVE = ["NVE", "https://www.nve.no/energi/energisystem/vannkraft/vannkraftdatabase/"];
