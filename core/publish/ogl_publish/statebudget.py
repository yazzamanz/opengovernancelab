"""The state budget as one set of figures: what the state spends, per ministry and chapter, and where the money comes from.

The pyramid in Utforsk, Lovlab and the simulators read the same figures from here, for the newest budget and the one before it, as Stortinget adopted them.
Amounts are whole kroner and never negative for an ordinary income.

Three things stand apart from ordinary spending and income, because adding them in would count money twice:

- **Petroleum.** What the state earns on oil and gas goes to the oil fund (Statens pensjonsfond utland), after what the state itself puts into the fields.
- **The oil fund.** The transfer into it, and the transfer out of it that pays for what ordinary income does not.
- **Loans and capital** (posts 90-99): money lent and paid back.

Stortinget adopts a budget that balances: ordinary spending is ordinary income and the transfer from the fund, to the krone, and what petroleum leaves is the transfer
into the fund. ``balance`` gives both sums, so a figure lost on the way shows. Which income goes in which group is this project's own sorting, by chapter and post,
and so is who gets the money first (``RECEIVERS``).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from . import ministry

TABLE = "state_budget_post"
SPENDING, INCOME = "spending", "income"
ORDINARY, PETROLEUM, FUND, LOANS = PARTS = ("ordinary", "petroleum", "oil_fund", "loans_and_capital")
PETROLEUM_SPENDING = ("2440",)                                  # the state's own share of the fields (SDØE)
PETROLEUM_INCOME = ("5440", "5507", "5508", "5509", "5685")     # SDØE, the taxes and fees on petroleum, and the dividend from Equinor
FROM_FUND = "5800"
_COMPANIES = {"5501": (74, 76, 77, 78, 79), "5502": (70, 71)}

# In the order a page shows them: id, what a reader calls it, and what is in it.
GROUPS: tuple[tuple[str, str, str], ...] = (
    ("vat", "Merverdiavgift", "Avgiften på det meste vi kjøper av varer og tjenester."),
    ("tax_people", "Skatt fra folk", "Statens del av skatten på lønn, pensjon og annen inntekt, trinnskatt og formuesskatt."),
    ("employers", "Arbeidsgiveravgift", "Det arbeidsgivere betaler til folketrygden av lønnen de utbetaler."),
    ("social_security", "Trygdeavgift", "Det folk betaler til folketrygden av lønn, pensjon og næringsinntekt."),
    ("tax_companies", "Skatt fra selskaper", "Skatt på overskudd utenom olje og gass, finansskatt og kildeskatt på utbytte, renter og leie til utlandet."),
    ("fees", "Særavgifter og toll", "Avgifter på blant annet biler, drivstoff, CO₂-utslipp, strøm, alkohol, tobakk og boligkjøp, sektoravgifter og toll."),
    ("returns", "Renter og utbytte", "Renter på lån staten har gitt, utbytte fra selskaper utenom Equinor, og overføringer fra Norges Bank og Statens pensjonsfond Norge."),
    ("other", "Andre inntekter", "Gebyrer, salg, refusjoner og andre inntekter hos departementer og etater."),
    ("fund", "Fra oljefondet", "Det staten henter fra Statens pensjonsfond utland for å dekke det de andre inntektene ikke dekker."),
    ("petroleum", "Olje og gass", "Skatt fra oljeselskapene, statens egne andeler i feltene, CO₂-avgift på sokkelen og utbytte fra Equinor. Pengene går inn i oljefondet."),
)

# What a reader has to know to read a change right, for one year only. Written by a language model from Stortinget's own tax decisions, which are linked; a new year needs its own.
_VEDTAK = "https://www.stortinget.no/no/Saker-og-publikasjoner/Vedtak/Vedtak/Sak/?did="
_WRITTEN = {"generated_by": {"model": "Claude Opus", "version": "5.6"}, "written_on": "2026-12-26", "review_status": "unreviewed"}
NOTES: dict[tuple[int, str], dict[str, Any]] = {
    (2027, "tax_people"): {
        "text": "Nedgangen betyr ikke at skattesatsen for folk går ned like mye. Staten tar 5,75 prosent av alminnelig inntekt i 2027, mot 8,25 prosent i 2026. Samtidig øker den høyeste satsen for kommunene fra 11,35 til 13,40 prosent, "
                "og for fylkeskommunene fra 2,40 til 2,85 prosent. Til sammen er det 22 prosent begge år. I deler av Nord-Troms og i Finnmark er statens sats lavere.",
        "links": [{"words": "Skattevedtaket for 2027", "url": _VEDTAK + "40037541&p=200450"}, {"words": "Skattevedtaket for 2026", "url": _VEDTAK + "40035790&p=104911"}]},
    (2027, "social_security"): {
        "text": "Satsen på lønn går ned fra 7,6 til 7,5 prosent, og på næringsinntekt fra 10,8 til 10,7 prosent. Det forklarer bare en liten del av nedgangen. Vedtakene sier ikke hva resten kommer av.",
        "links": [{"words": "Vedtaket om folketrygdavgifter for 2027", "url": _VEDTAK + "40037542&p=200450"}, {"words": "Vedtaket for 2026", "url": _VEDTAK + "40035791&p=104911"}]},
}


def income_group(chapter: str, post: int) -> str | None:
    """The group an income stands in, or None for loans paid back and new state debt."""
    if post >= 90:
        return None
    if chapter in PETROLEUM_INCOME:
        return "petroleum"
    if chapter == FROM_FUND:
        return "fund"
    if chapter in ("5501", "5502"):
        return "tax_companies" if post in _COMPANIES[chapter] else "tax_people"
    if chapter == "5521":
        return "vat"
    if chapter == "5700":
        return {71: "social_security", 72: "employers"}.get(post, "other")
    if "5511" <= chapter <= "5583":
        return "fees"
    return "returns" if chapter == "5351" or "5600" <= chapter <= "5699" else "other"


def part_of_income(chapter: str, post: int) -> str:
    return {None: LOANS, "petroleum": PETROLEUM, "fund": FUND}.get(income_group(chapter, post), ORDINARY)


def part_of_spending(chapter: str, post_group: str) -> str:
    return LOANS if post_group == ministry.APART else FUND if chapter == ministry.OIL_FUND else PETROLEUM if chapter in PETROLEUM_SPENDING else ORDINARY


# Who gets the money first when the state pays it out: id, what a reader calls them, and what is in it. A krone is counted once, with the first who gets it: what a kommune or a
# hospital pays on to others stands with the kommune and the hospital. So the receivers add up to ordinary spending, as the groups of income and the fund do. Loans, the money put
# into the oil fund and the state's own oil fields have no receiver.
RECEIVERS: tuple[tuple[str, str, str], ...] = (
    ("pension", "Pensjonister og etterlatte", "Alderspensjon, avtalefestet pensjon, statens tilskudd til Statens pensjonskasse og stønad til etterlatte."),
    ("sick", "Syke og uføre", "Sykepenger, arbeidsavklaringspenger, uføretrygd, og stønad til hjelpemidler og grunnleggende behov."),
    ("families", "Barnefamilier", "Barnetrygd, foreldrepenger, kontantstøtte, bidragsforskott og stønad til enslige foreldre."),
    ("jobless", "Arbeidssøkere", "Dagpenger, arbeidsmarkedstiltak og lønnsgaranti ved konkurs."),
    ("students", "Studenter og elever", "Stipend, og det studielånene koster staten i renter og avskrivning."),
    ("housing", "De som får bostøtte", "Bostøtte fra Husbanken."),
    ("power", "Strømkunder", "Norgespris, strømstøtte og andre ordninger som gjør strømmen billigere."),
    ("kommuner", "Kommuner og fylkeskommuner", "Rammetilskudd og andre tilskudd. Kommunene bruker pengene på blant annet skole, barnehage og omsorg."),
    ("hospitals", "Sykehusene", "Bevilgningene til de fire regionale helseforetakene."),
    ("care", "Leger, tannleger og medisin", "Det folketrygden betaler til fastleger, spesialister, tannleger, psykologer, fysioterapeuter og apotek."),
    ("schools", "Universiteter, skoler og forskning", "Universiteter, høyskoler, private skoler, folkehøyskoler og forskning gjennom Norges forskningsråd."),
    ("state", "Politi, Nav og resten av staten", "Drift og investeringer i departementer og etater, blant annet politiet, Nav, domstolene, fengslene og Skatteetaten."),
    ("defence", "Forsvaret", "Drift, materiell og bygg. Militær støtte til Ukraina står under andre land."),
    ("roads", "Vei, bane og reiser", "Riksveier, jernbane, ferjer, tog og flyruter staten betaler for."),
    ("abroad", "Ukraina og andre land", "Støtte til Ukraina, bistand, EØS-midler, internasjonale organisasjoner og utenrikstjenesten."),
    ("farming", "Bønder og reindrift", "Støtten etter jordbruksavtalen og reindriftsavtalen, og andre tilskudd til landbruket."),
    ("business", "Bedrifter", "Tilskudd og kjøp av tjenester fra næringslivet, blant annet CO₂-kompensasjon, posttjenester og næringsrettet forskning."),
    ("associations", "Kultur, frivillige og trossamfunn", "NRK, teatre, museer, idrett, frivillige organisasjoner, Den norske kirke og andre tros- og livssynssamfunn."),
    ("lenders", "De som har lånt staten penger", "Rentene på statsgjelden."),
    ("others", "Andre", "Tilskudd som ikke hører til i en av de andre gruppene, blant annet til private og ideelle virksomheter."),
)
# The sorting was made by a language model and nobody has checked it, so it is handed on with that said.
RECEIVERS_BY = dict(_WRITTEN)
_WHOLE_CHAPTERS = {chapter: key for key, chapters in {
    "abroad": ("0288", "1482", "1750"), "lenders": ("1650", "1651"), "hospitals": ("0732",), "care": ("2711", "2751", "2752", "2755", "2756"),
    "pension": ("0611", "0612", "0613", "0614", "0616", "0666", "2670", "2680"), "sick": ("2650", "2651", "2655", "2661", "2686"), "families": ("0844", "0845", "2530", "2531", "2620"),
    "roads": ("1310", "1315", "1320", "1321", "1330", "1352", "1358"), "associations": ("0320", "0880", "0881")}.items() for chapter in chapters}
_SCHOOLS = ("0228", "0231", "0240", "0241", "0253", "0260", "0270", "0271", "0272", "0273", "0274", "0275", "0276", "0285")
_POSTS = {("0581", 70): "housing", ("0667", 70): "pension", ("0667", 71): "sick", **{("1820", post): "power" for post in (75, 77, 78, 79)}, **{("2410", post): "students" for post in (50, 70, 71, 72, 73, 74)}}


def receiver(chapter: str, post: int, post_group: str, name: str | None) -> str | None:
    """Who gets the money first, or None for spending that is not ordinary. ``name`` is the ministry of the chapter."""
    if part_of_spending(chapter, post_group) != ORDINARY:
        return None
    of_ministry = (name or "").startswith
    if post_group == "transfers_to_kommuner" and chapter not in ("0288", "1482", "1750") and not of_ministry("Utenriks"):
        return "kommuner"
    if (chapter, post) in _POSTS:
        return _POSTS[chapter, post]
    if chapter in _WHOLE_CHAPTERS:
        return _WHOLE_CHAPTERS[chapter]
    if of_ministry("Forsvars"):
        return "defence"
    if of_ministry("Utenriks"):
        return "abroad"
    if chapter in ("0634", "2541", "2542") and post >= 70:
        return "jobless"
    if chapter in _SCHOOLS and post >= 50:
        return "schools"
    if of_ministry("Landbruks") and post >= 50:
        return "farming"
    if post_group != "transfers_to_others":
        return "state"
    if of_ministry("Kultur"):
        return "associations"
    return "business" if of_ministry(("Nærings", "Klima", "Energi")) or chapter in ("1370", "1380") else "others"



def _title(text: str) -> str:
    """A post's name without the dots and spaces the decision fills its table with."""
    return re.sub(r"\s*(\.\.\.|:)?\s*$", "", text).replace(" ,", ",")


def post_rows(dfo: Iterable[Mapping[str, Any]], decisions: Iterable[Mapping[str, Any]] = (), placed: Mapping[str, str] | None = None) -> list[dict[str, Any]]:
    """Every post of the newest budget and the one before it, spending and income. ``placed`` is the ministry of each spending chapter, as ``ministry_budget`` has it.

    DFØ writes an income as a negative amount and Stortinget as a positive; here it is positive.
    """
    lines = list(dfo)
    owner: dict[str, tuple[int, str]] = {}
    for r in lines:
        if r["year"] >= owner.get(r["kapittel"], (0, ""))[0]:
            owner[r["kapittel"]] = (r["year"], r["fagdepartement"]["name"])
    ministries = {**{chapter: name for chapter, (_, name) in owner.items()}, **(placed or {})}
    newest = max(r["year"] for r in lines)
    adopted = [(int(d["session"][5:]), d, a) for d in decisions if d["kind"] == "budget" for a in d["appropriations"]]
    last = max([newest, *(year for year, _, a in adopted if int(a["kapittel"]) < 3000)])
    found: dict[tuple[int, str, int], dict[str, Any]] = {}

    def put(year: int, chapter: str, post: int, title: str, post_title: str, amount: int, source: str, url: str) -> None:
        income = int(chapter) >= 3000
        group = None if income else ministry.group_of(post)
        row = found.setdefault((year, chapter, post), {
            "year": year, "chapter": chapter, "post": post, "side": INCOME if income else SPENDING, "chapter_title": title, "post_title": _title(post_title), "post_group": group, "ministry": ministries.get(chapter),
            "income_group": income_group(chapter, post) if income else None, "part": part_of_income(chapter, post) if income else part_of_spending(chapter, group), "amount": 0, "source": source, "source_url": url})
        row["amount"] += amount

    for r in lines:
        if r["year"] in (last, last - 1) and r["adopted_rows"]:
            put(r["year"], r["kapittel"], int(r["post"]), r["kapittel_name"], r["post_name"], -r["adopted"] if r["side"] == "income" else r["adopted"], "dfo", ministry.DFO_PAGE)
    for year, d, a in adopted:
        if year == last > newest:
            put(year, a["kapittel"], int(a["post"]), a["kapittel_name"], a["post_name"], a["amount"], "stortinget", d["provenance"]["source_page"])
    return [found[k] for k in sorted(found)]


def balance(rows: Iterable[Mapping[str, Any]]) -> dict[str, int]:
    """The parts of one year's budget, and what is left over in each of the two sums that should come to nothing."""
    out, into = dict.fromkeys(PARTS, 0), dict.fromkeys(PARTS, 0)
    for r in rows:
        (into if r["side"] == INCOME else out)[r["part"]] += r["amount"]
    return {"spending": out[ORDINARY], "income": into[ORDINARY], "from_fund": into[FUND], "left_over": into[ORDINARY] + into[FUND] - out[ORDINARY],
            "petroleum_income": into[PETROLEUM], "petroleum_spending": out[PETROLEUM], "to_fund": out[FUND], "petroleum_left_over": into[PETROLEUM] - out[PETROLEUM] - out[FUND],
            "lent": out[LOANS], "paid_back_and_borrowed": into[LOANS]}


def of(rows: Iterable[Mapping[str, Any]] | None) -> dict[str, Any] | None:
    """The whole answer from the rows of ``state_budget_post``, or None when the build has none."""
    rows = list(rows or ())
    if not rows:
        return None
    now = max(r["year"] for r in rows)
    before = now - 1

    def both(some: Iterable[Mapping[str, Any]]) -> dict[str, int]:
        some = list(some)
        return {"before": sum(r["amount"] for r in some if r["year"] == before), "now": sum(r["amount"] for r in some if r["year"] == now)}

    counted = [r for r in rows if r["side"] == SPENDING and r["part"] in (ORDINARY, PETROLEUM)]
    posts: dict[tuple[str, int], list[Mapping[str, Any]]] = {}
    for r in rows:
        posts.setdefault((r["chapter"], r["post"]), []).append(r)

    def line(held: list[Mapping[str, Any]]) -> dict[str, Any]:
        newest = max(held, key=lambda r: r["year"])
        kind = "income_group" if newest["side"] == INCOME else "post_group"
        to: dict[str, Any] = {}
        if newest["side"] != INCOME:   # the sorting is a model's, so each line that has it says so itself: a line read alone is marked too
            to["receiver"] = receiver(newest["chapter"], newest["post"], newest["post_group"], newest["ministry"])
            to["receiver_by"] = RECEIVERS_BY if to["receiver"] else None
        return {**{k: newest[k] for k in ("chapter", "post", "chapter_title", "post_title", "ministry", kind, "part")}, **to, **both(held), "source": newest["source"], "source_url": newest["source_url"], "source_url_before": next((r["source_url"] for r in held if r["year"] == before), None)}

    def side(which: str) -> list[dict[str, Any]]:
        return [line(posts[k]) for k in sorted(posts) if posts[k][0]["side"] == which]

    spent = side(SPENDING)
    return {
        "year_before": before, "year": now, "unit": "kroner", "status": "adopted", "adopted_by": next(r["source"] for r in rows if r["year"] == now), "total": both(counted),
        "ministries": [{"ministry": m, **both(r for r in counted if r["ministry"] == m)} for m in sorted({r["ministry"] for r in counted if r["ministry"]})],
        "income": [{"id": key, "title": title, "what": what, "counted": key != "petroleum", **both(r for r in rows if r["income_group"] == key), "note": {**NOTES[now, key], **_WRITTEN} if (now, key) in NOTES else None} for key, title, what in GROUPS],
        "receivers": [{"id": key, "title": title, "what": what, **{year: sum(r[year] for r in spent if r["receiver"] == key) for year in ("before", "now")}, **RECEIVERS_BY} for key, title, what in RECEIVERS], "receivers_by": RECEIVERS_BY,
        "balance": [{"year": year, **balance(r for r in rows if r["year"] == year)} for year in (before, now)],
        "spending_lines": spent, "income_lines": side(INCOME),
    }
