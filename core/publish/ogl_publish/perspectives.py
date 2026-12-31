"""Three ways to see the country in the pyramid: what it has, how people fare, and what it lives by (the owner, 26 December 2026).

``PERSPECTIVES`` is the owner's own three, in short words, each with the themes under it. A theme has figures and laws:

- **A figure** is SSB's own for the whole country, read when the build runs (``ssb_pxweb.country_figures``), or worked out here from
  SSB's counts of residents by age. A theme that lacks a figure we looked for says so in ``gap``.
- **A tie** says that a law carries a theme. A language model chose which, before the build, as lines of kind ``perspective_tie``. Each
  rests on words in one section of the law, and the build looks those words up. What the check cannot see is whether another law
  matters more; the lists are a choice and are not complete.
- **A brief** is what a language model makes of the figures of one perspective, as lines of kind ``perspective_brief``: what
  stands out, and what can be done. No figure is written in it. ``{id}`` is the newest figure, ``{id@2020}`` that of one year, and
  the build puts them in. The brief names the year of each figure it was read with and which way it moved. When SSB has a newer
  year, or the figure no longer moved that way, the brief is left out until it has been read again.

Nothing is scored, and no perspective is set above another.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterable, Mapping
from typing import Any

from .groups import mark
from .modeltext import REVIEW_STATUS, closed_up

TIE, BRIEF, FIGURE = "perspective_tie", "perspective_brief", "perspective_figure"
TIE_FIELDS = {"id", "kind", "written_on", "generated_by", "review_status", "about", "theme", "section_id", "quote"}
BRIEF_FIELDS = {"id", "kind", "written_on", "generated_by", "review_status", "perspective", "read_with", "moved", "headline", "notice", "ways"}
SSB_RECORD = "country_figure"
AGES = "ages"
STATBANK = "https://www.ssb.no/statbank/table/"
WORKING, OLDEST, YOUNG = (20, 66), (80, None), (0, 17)


def _figure(key: str, title: str, unit: str, *, factor: float = 1, decimals: int = 0, note: str | None = None, ages: str | None = None) -> dict[str, Any]:
    return {"id": key, "title": title, "unit": unit, "factor": factor, "decimals": decimals, "note": note, "ages": ages}


def _theme(key: str, name: str, says: str, *figures: dict[str, Any], gap: str | None = None) -> dict[str, Any]:
    return {"id": key, "name": name, "says": says, "figures": figures, "gap": gap}


# The first figure of a theme is the one that stands in the picture, with ``says``: a few words on what it is. ``factor`` takes SSB's own unit to the one shown.
PERSPECTIVES: tuple[dict[str, Any], ...] = (
    {"id": "ressurser", "name": "Ressursene våre", "short": "Ressurser", "asks": "Hva landet har av folk, penger, energi, mat, boliger, kunnskap og natur, hva vi bruker dem på, og hva som er igjen.", "themes": (
        _theme("folk", "Folk", "innbyggere", _figure("innbyggere", "Innbyggere", "millioner", factor=1e-6, decimals=2, ages="residents"), _figure("sysselsatte", "Folk i arbeid", "millioner", factor=1e-3, decimals=2)),
        _theme("penger", "Penger", "spart, minus gjeld", _figure("offentlig-formue", "Det stat og kommuner eier i penger og verdipapirer, etter at gjelden er trukket fra", "mrd. kr", factor=1e-3, note="Oljefondet er med. Prisstigningen er ikke trukket fra. Bygg, veier og annen eiendom er ikke med."),
               _figure("offentlige-utgifter", "Det stat og kommuner bruker på et år", "mrd. kr", factor=1e-3)),
        _theme("energi", "Energi", "strøm laget", _figure("kraft-laget", "Strøm laget i Norge", "TWh", factor=1e-3), _figure("kraft-brukt", "Strøm brukt i Norge", "TWh", factor=1e-3, note="Tap i nettet er ikke med."),
               _figure("strompris", "Strøm og nettleie for husholdninger", "øre per kWh", decimals=0, note="Med avgifter, etter at strømstøtten er trukket fra. Snitt for året.")),
        _theme("mat", "Mat", "korn høstet", _figure("korn", "Korn høstet i Norge", "tusen tonn"), _figure("jordbruksareal", "Jord i bruk", "millioner dekar", factor=1e-6, decimals=2),
               gap="SSB har ikke tall på hvor stor del av maten vi lager selv."),
        _theme("boliger", "Boliger", "boliger", _figure("boliger", "Boliger, også de som står tomme", "millioner", factor=1e-6, decimals=2), _figure("boliger-fullfoert", "Nye boliger på et år", "tusen", factor=1e-3, decimals=1),
               _figure("trangbodd", "Folk som bor trangt", "%", decimals=1)),
        _theme("kunnskap", "Kunnskap", "har høyere utdanning", _figure("hoeyere-utdanning", "Voksne med høyere utdanning", "%", decimals=1, note="Folk på 16 år og over."), _figure("utdanning-utgifter", "Det stat og kommuner bruker på utdanning", "mrd. kr", factor=1e-3)),
        _theme("natur", "Natur og klima", "klimagasser", _figure("klimagasser", "Utslipp av klimagasser", "mill. tonn", factor=1e-3, decimals=1), _figure("vernet-areal", "Vernet natur på land", "tusen km²", factor=1e-3, decimals=1),
               _figure("elbiler", "Elbiler på veiene", "tusen", factor=1e-3)),
    )},
    {"id": "helse", "name": "Helsen og tryggheten vår", "short": "Helse og trygghet", "asks": "Hvordan folk har det, hvilke tjenester hver innbygger er garantert, om de faktisk får dem, og om det vi ikke kan være uten, som strøm og vann, tåler en krise.", "themes": (
        _theme("livet", "Liv og helse", "forventet levealder", _figure("levealder", "Forventet levealder", "år", decimals=1), _figure("helse-utgifter", "Det stat og kommuner bruker på helse", "mrd. kr", factor=1e-3),
               _figure("ensomhet", "Voksne som er mye plaget av ensomhet", "%", decimals=1, note="Folk på 18 år og over som sier de er ganske eller veldig mye plaget.")),
        _theme("tjenester", "Tjenester vi har rett til", "på liste uten fastlege", _figure("uten-fastlege", "Folk på en fastlegeliste uten lege", "tusen", factor=1e-3), _figure("tannlege-udekket", "Trengte tannlege, men tok ikke kontakt", "%"),
               gap="Vi har ikke ett tall på hvor mange som får alt de har krav på. Det måles ikke samlet."),
        _theme("inntekt", "En inntekt å leve av", "har lenge lav inntekt", _figure("lavinntekt", "Folk med lav inntekt i flere år", "%", decimals=1, note="Under 60 prosent av midterste inntekt, regnet over tre år."), _figure("lavinntekt-barn", "Barn i familier med lav inntekt i flere år", "%", decimals=1),
               _figure("reallonn", "Så mye steg lønnen mer enn prisene", "%", decimals=1, note="Endring fra året før. Under null betyr at folk fikk råd til mindre."), _figure("priser", "Prisene på det vi kjøper", "", decimals=0, note="Konsumprisindeksen, snitt for året. 2025 er satt til 100."),
               _figure("boligpris", "Prisene på brukte boliger", "", decimals=0, note="SSBs indeks. 2015 er satt til 100. Prisstigningen ellers er ikke trukket fra."),
               _figure("formue-topp", "Det de ti prosentene med mest formue eier av alt", "%", decimals=1, note="Beregnet formue i husholdningene, etter at gjelden er trukket fra.")),
        _theme("infrastruktur", "Vann, strøm og nett", "av vannverkene øvde", _figure("vann-oevelse", "Kommunale vannverk som øvde på en krise", "%", decimals=1), _figure("vann-avbrudd", "Timer uten vann i året, i snitt", "timer", decimals=1), _figure("vann-lekkasje", "Vann som lekker ut på veien", "%", decimals=1),
               gap="Tallene gjelder kommunalt vann. For strøm, nett og veier har vi ikke hentet samme slags tall ennå."),
        _theme("forsvar", "Forsvar og beredskap", "til forsvar", _figure("forsvar-utgifter", "Det stat og kommuner bruker på forsvar", "mrd. kr", factor=1e-3)),
        _theme("hverdag", "Trygg i hverdagen", "anmeldt vold per 1000", _figure("vold", "Anmeldt vold og mishandling per 1000 innbyggere", "", decimals=1, note="Tallet viser det som er anmeldt. Det kan stige fordi flere anmelder."), _figure("trafikkdrepte", "Drept i trafikken", "")),
        _theme("rettsstat", "Rettssikkerhet og tillit", "har høy tillit til rettsvesenet", _figure("tillit-rettsvesen", "Har høy tillit til rettsvesenet", "%", decimals=1), _figure("tillit-politisk", "Har høy tillit til det politiske systemet", "%", decimals=1),
               _figure("valgdeltakelse", "Stemte ved stortingsvalget", "%", decimals=1, note="Av dem som hadde stemmerett.")),
    )},
    {"id": "verdier", "name": "Evnen vår til å skape verdier", "short": "Verdiskaping", "asks": "Hva vi lever av i dag og i morgen, sammen med andre land, og hva som skal til for å holde løftene også for dem som kommer etter oss.", "themes": (
        _theme("naeringer", "Det vi lever av i dag", "skapt på fastlandet", _figure("bnp-fastland", "Verdiskaping i Fastlands-Norge", "mrd. kr", factor=1e-3, note="BNP uten olje, gass og utenriks sjøfart, i faste 2023-priser.")),
        _theme("arbeid", "Arbeid og deltakelse", "unge utenfor", _figure("neet", "Unge utenfor jobb og skole", "%", decimals=1, note="Folk fra 15 til 29 år som ikke er i arbeid, utdanning eller arbeidsmarkedstiltak."), _figure("sykefravaer", "Sykefravær", "%", decimals=1, note="Egenmeldt og legemeldt, av alle avtalte dagsverk.")),
        _theme("handel", "Handel med andre land", "solgt til utlandet", _figure("eksport", "Varer og tjenester solgt til utlandet", "mrd. kr", factor=1e-3), _figure("eksport-olje", "Olje og gass solgt til utlandet", "mrd. kr", factor=1e-3), _figure("import", "Varer og tjenester kjøpt fra utlandet", "mrd. kr", factor=1e-3)),
        _theme("morgendagen", "Det vi skal leve av", "til forskning", _figure("forskning", "Forskning og utvikling", "mrd. kr", factor=1e-3, decimals=1, note="I faste 2015-priser, både bedrifter og det offentlige. Siste år er foreløpig.")),
        _theme("etter-oss", "De som kommer etter oss", "i arbeidsalder per 80+", _figure("yrkesaktive", "Folk fra 20 til 66 år for hver som er 80 eller eldre", "", decimals=1, ages="ratio", note="Tallene etter i år er SSBs framskriving."),
               _figure("eldre", "Folk som er 80 år eller eldre", "tusen", factor=1e-3, ages="oldest", note="Tallene etter i år er SSBs framskriving."), _figure("barn", "Barn og unge under 18 år", "tusen", factor=1e-3, ages="young", note="Tallene etter i år er SSBs framskriving."),
               _figure("fruktbarhet", "Barn hver kvinne får i snitt", "", decimals=2, note="Samlet fruktbarhetstall. Rundt 2,1 holder folketallet oppe uten innvandring.")),
    )},
)
THEMES = {t["id"]: (p["id"], t) for p in PERSPECTIVES for t in p["themes"]}
FIGURES = {f["id"]: f for _, t in THEMES.values() for f in t["figures"]}


def figure_rows(ssb: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Every figure with its years, in the unit it is shown in. A year SSB has no figure for is left out."""
    records = list(ssb)
    lines = {r["line"]: r for r in records if r["type"] == SSB_RECORD}
    ages = [r for r in records if r["type"] == "national_age" and r["alternative"] in (None, "MMM")]
    rows = []
    for theme, (_, t) in THEMES.items():
        for position, f in enumerate(t["figures"]):
            ahead: list[str] = []
            if f["ages"]:
                people = _residents(ages, f["ages"])
                if not people:
                    continue
                years, ahead = people
                table, data_url, summed = "07459", next(r["provenance"]["source_url"] for r in ages if r["status"] == "registered"), True
            elif f["id"] in lines:
                line = lines[f["id"]]
                years = {y: v for y, v in line["years"].items() if v is not None}
                table, data_url, summed = line["table"], line["provenance"]["source_url"], bool(line["added_over"])
            else:
                continue
            if years:
                rows.append({"id": f["id"], "theme": theme, "position": position, "title": f["title"], "unit": f["unit"], "decimals": f["decimals"], "note": f["note"], "years": {y: round(v * f["factor"], 4) for y, v in years.items()},
                             "projected": ahead, "summed": summed, "table": table, "url": STATBANK + table, "data_url": data_url})
    return rows


def _residents(ages: list[Mapping[str, Any]], what: str) -> tuple[dict[str, float], list[str]] | None:
    """The residents on 1 January, those of some ages, or those of working age for each of the oldest. All but the first also for the years SSB projects, in its main alternative."""
    def count(status: str, low: int = 0, high: int | None = None) -> dict[str, int]:
        found: dict[str, int] = {}
        for r in ages:
            if r["status"] == status and low <= r["age"] and (high is None or r["age"] <= high):
                for year, n in r["years"].items():
                    found[year] = found.get(year, 0) + n
        return found
    registered = count("registered")
    if not registered:
        return None
    if what == "residents":
        return dict(sorted(registered.items())), []
    if what == "ratio":
        share = lambda status: {y: n / old for y, n in count(status, *WORKING).items() if (old := count(status, *OLDEST).get(y))}  # noqa: E731
    else:
        share = lambda status: count(status, *{"oldest": OLDEST, "young": YOUNG}[what])  # noqa: E731
    now = share("registered")
    ahead = {y: v for y, v in share("projected").items() if y > max(now)}
    return dict(sorted({**now, **ahead}.items())), sorted(ahead)


def newest(row: Mapping[str, Any]) -> str:
    """The newest year that is counted and not projected."""
    return max(y for y in row["years"] if y not in row["projected"])


def said(row: Mapping[str, Any], year: str | None = None) -> str:
    """A figure in Norwegian words: ``1 213,7 mrd. kr``."""
    number = f"{row['years'][year or newest(row)]:,.{row['decimals']}f}".replace(",", "\u00a0").replace(".", ",").replace("-", "−")
    return (f"{number} {row['unit']}" if row["unit"] else number).replace(" ", "\u00a0")


def check_tie(tie: Mapping[str, Any], laws: Mapping[str, Any], sections: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """Why a tie may not be shown; nothing when it may."""
    if set(tie) != TIE_FIELDS or not isinstance(tie["quote"], str) or not tie["quote"].strip():
        return ["tie_not_read"]
    reasons = [] if tie["theme"] in THEMES else ["theme_not_known"]
    if tie["about"] not in laws:
        return [*reasons, "not_in_build"]
    section = sections.get(tie["section_id"])
    if section is None or section["document_id"] != tie["about"]:
        reasons.append("section_not_in_the_law")
    elif section["status"] == "repealed":
        reasons.append("section_repealed")
    elif closed_up(tie["quote"]) not in closed_up(section["text"]):
        reasons.append("words_not_there")
    return reasons


_SLOT = re.compile(r"\{([a-z-]+)(?:@(\d{4}))?\}")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?\s*(?:%|prosent|kroner|kr|mrd|mill|tusen|TWh|tonn|km)")


def texts_of(brief: Mapping[str, Any]) -> list[str]:
    return [brief["headline"], *brief["notice"], *(w[k] for w in brief["ways"] for k in ("what", "gives", "costs"))]


def check_brief(brief: Mapping[str, Any], figures: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """Why a brief may not be shown; nothing when it may. ``figures``: the rows of the build by id."""
    if set(brief) != BRIEF_FIELDS or not brief["notice"] or len(brief["ways"]) < 2 or any(set(w) != {"what", "gives", "costs"} for w in brief["ways"]):
        return ["brief_not_read"]
    reasons = [] if brief["perspective"] in {p["id"] for p in PERSPECTIVES} else ["perspective_not_known"]
    slots = [(key, year) for text in texts_of(brief) for key, year in _SLOT.findall(text)]
    if any(_NUMBER.search(_SLOT.sub("", text)) for text in texts_of(brief)):
        reasons.append("a_figure_is_written_in_the_text")
    if missing := {key for key, _ in slots} | set(brief["read_with"]) | {m[0] for m in brief["moved"]}:
        if missing - set(figures):
            return [*reasons, "figure_not_in_build"]
    if {key for key, _ in slots} - set(brief["read_with"]):
        reasons.append("figure_without_the_year_it_was_read_with")
    if any(newest(figures[key]) != year for key, year in brief["read_with"].items()):
        reasons.append("newer_figure")
    if any(year and year not in figures[key]["years"] for key, year in slots):
        reasons.append("year_not_there")
    for key, start, end, way in brief["moved"]:
        years = figures[key]["years"]
        if start not in years or end not in years or not ({"up": years[end] > years[start], "down": years[end] < years[start]}.get(way)):
            reasons.append("moved_another_way")
    return sorted(set(reasons))


def filled(text: str, figures: Mapping[str, Mapping[str, Any]]) -> str:
    return _SLOT.sub(lambda m: said(figures[m[1]], m[2]), text)


def marked(row: Mapping[str, Any]) -> bool:
    return bool(row["generated_by"].get("model") and row["generated_by"].get("version") and row["review_status"] == REVIEW_STATUS and row["mark"] == mark(row["generated_by"], row["written_on"]))


def tables(has: Any) -> tuple[str, ...]:
    return tuple(t for t in (FIGURE, TIE, BRIEF) if has(t)) if has(FIGURE) else ()


def of(db: sqlite3.Connection, at: Mapping[str, int], has: Any) -> dict[str, Any] | None:
    """``list``: each perspective with its brief and themes, each theme with its figures. ``ties``: theme, node, section id, number and words. None when the build has no figures: the laws alone would not say how it goes."""
    figures: dict[str, list[dict[str, Any]]] = {}
    if has(FIGURE):
        for r in db.execute(f'SELECT * FROM "{FIGURE}" ORDER BY theme, position'):
            figures.setdefault(r["theme"], []).append({k: r[k] for k in ("id", "title", "unit", "decimals", "note", "table", "url")} | {"years": json.loads(r["years"]), "projected": json.loads(r["projected"]), "summed": bool(r["summed"])})
    order = {key: i for i, key in enumerate(THEMES)}
    rows = [r for r in db.execute(f'SELECT t.*, s.number FROM "{TIE}" t LEFT JOIN "section" s ON s.id = t.section_id ORDER BY t.id') if r["about"] in at] if has(TIE) else []
    if not figures:
        return None
    briefs = {r["perspective"]: {k: json.loads(r[k]) if k in ("notice", "ways") else r[k] for k in ("headline", "notice", "ways", "mark", "review_status")} for r in db.execute(f'SELECT * FROM "{BRIEF}"')} if has(BRIEF) else {}
    return {"list": [{k: p[k] for k in ("id", "name", "short", "asks")} | {"brief": briefs.get(p["id"]), "themes": [{"id": t["id"], "at": order[t["id"]], "name": t["name"], "says": t["says"], "gap": t["gap"], "figures": figures.get(t["id"], [])} for t in p["themes"]]} for p in PERSPECTIVES],
            "ties": sorted([order[r["theme"]], at[r["about"]], r["section_id"], r["number"], r["quote"]] for r in rows), "marks": sorted({r["mark"] for r in rows}), "review_status": REVIEW_STATUS}
