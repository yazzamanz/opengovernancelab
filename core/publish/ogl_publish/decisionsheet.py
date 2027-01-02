"""The gate in front of a decision sheet: one decision, "as today" and at least two other courses, set against the same points (issue #464).

A sheet is written by a language model before the build and given to it as one line of kind ``decision_sheet`` in the
file of drafts (``--model-drafts``). No model is called here or on the portal. The contract has the format, field by field.

**Two kinds of fault, and they end differently.**

- *The sheet itself is wrong* (``form_faults``): an option lacks a point the others have, a claim names no fact, no fact is
  a section of a law, a figure is typed in, or a field is there that the format does not know, such as a score. That does not
  change from night to night, so it is a hard check: the build stops.
- *The sheet no longer fits tonight's data* (``check``): a cited section is gone, repealed or worded in another way, a
  figure has changed. Then the analysis may no longer follow. The sheet is left out whole, the build's notes say why, and
  the build goes on.

**What the gate cannot see.** Whether an outside page says what the fact says it does, whether an analysis follows from its
facts, whether a figure is the right one for the words around it, a figure or a recommendation told in words the rules here do
not know ("en håndfull", number words in nynorsk), whether the named weakest point is the weakest, whether another course is missing, and whether a name in the text is a private
person's. A person reads for those before the file is committed, and the text says that nobody has validated it.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any

from . import ssbexact
from .modeltext import REVIEW_STATUS, Sources, check_claim, mark, marking_faults, text_faults

KIND = "decision_sheet"
KINDS = ("fakta", "analyse", "forslag")
# What every option is set against, in the order the page shows them. The key is there in every option; null is "Ikke vurdert".
POINTS = ("law", "cost", "staff", "who_gains_who_loses", "risk", "can_be_undone")
FEWEST_OPTIONS = 2  # besides "as today"
FIELDS = {"id", "kind", "region_code", "service_area_id", "written_on", "generated_by", "review_status", "question", "headline", "who_decides", "decide_by", "why_now",
          "as_today", "options", "unknowns", "facts", "sections_sha256", "figures_sha256", "instead_of"}
STATEMENT, OPTION = {"kind", "text", "facts"}, {"title", "field", "what", "points", "weakest_point", "against"}
FACTS = {
    "section": {"from", "statement", "citations"},
    "source": {"from", "statement", "publisher", "title", "url", "read_on", "passages"},
    "build": {"from", "statement", "table", "key", "column"},
}
PASSAGES, SHORTEST_PASSAGE, LONGEST_PASSAGE = 3, 20, 700  # the source's own words, at most three pieces, each whole sentences in its own language
ROLES = ("must", "may", "how")  # how the model reads a cited section: what it demands, what it leaves open, how it is to be done; null when not read so
LONGEST_HEADLINE = 200
STATBANK = "https://www.ssb.no/statbank/table/"
NBSP = "\u00a0"
_PLACE = re.compile(r"\{([^{}]*)\}")
_VALUE = "value"  # a figure's own statement has its value at {value}
_QUOTED = re.compile(r"«[^«»]*»")
_MONTH = "januar|februar|mars|april|mai|juni|juli|august|september|oktober|november|desember"
_YEAR = r"(?:19|20)\d\d"
# A year is one only where it reads as one: after a word of time, alone or in a span, and with no thing to count after it.
_YEARS = rf"\b(?i:i|fra|innen|til|mot|for|før|etter|siden|per|mellom|år|{_MONTH}) {_YEAR}(?:(?:\s?[–-]\s?|, ){_YEAR})*(?: (?:og|til) {_YEAR})?"
_AFTER_YEAR = r"(?=\s*(?:$|[.,;:!?)»–-](?!\d)|(?:og|eller|men|til|fra|i|på|for|mot|med|av|ved|om|etter|før|enn|som|når|hvis|da|er|var|ble|blir|skal|vil|kan|må|har|hadde|ventes|koster|kostet)\b))"
_PEOPLE = r"\b(?i:innbyggere|personer|pasienter|brukere|barn|unge|voksne|eldre|alle|dem|de)(?: (?:som er|på|over|under|mellom|fra))*"
# The only digits a text may hold: a date, the number of an NOU, someone's age, a place in a law and a year.
_ALLOWED = re.compile(rf"\b\d{{1,2}}\. (?:{_MONTH})\b(?: {_YEAR}\b)?|\bNOU {_YEAR}: \d+\b|{_PEOPLE} \d{{1,2}}(?: (?:til|og) \d{{1,2}})? år\b|\b\d{{1,2}} år og (?:eldre|yngre)\b"
                      rf"|\b(?:LOV|FOR)-\d{{4}}-\d\d-\d\d(?:-\d+)?\b|§\s*\d{{1,3}}(?!\d)(?:-\d{{1,3}}(?!\d))*(?:\s?[a-z]\b)?(?: nr\. \d{{1,2}}\b)?|\b\d{{1,2}}\. ledd\b|{_YEARS}\b{_AFTER_YEAR}")
# Words that set one option above the others. A fact may say what a source recommends; the sheet itself recommends nothing.
# The rule is by form, so that a word nobody has thought of is stopped too: every superlative, "mest" with an adjective, "minst"
# where it does not count, and every comparative with "enn". What is let through is named: words that only look like one, and what compares with today or
# counts. A list follows for what recommends in another way.
_ADJECTIVE = r"\w*(?:ig|iv|som|sam|sk|ell|bar|full|ær|ant|ent|bel|bil|egnet|robust|enkel|solid|stabil)(?:t|e)?"
_NO_SUPERLATIVE = r"(?!(?:\w*tjeneste|\w*protest|\w*attest|(?:nord|sør)?vest|test|teste|rest|fest|\w*feste|hest|gjest|prest|lest|leste|neste|eneste|flest|fleste|mest|meste|best|beste|nærmest|nærmeste|senest|snarest|oftest)\b)"
_THAN_BEFORE = r"(?! (?:i dag|før|nå|tidligere|ventet|i fjor|landet|i landet)\b)"
_COUNTS = r"(?!(?:flere|færre|høyere|lavere|større|eldre|yngre|lengre|kortere|senere|tidligere)\b)"
_NUMBER_WORD = "to|tre|fire|fem|seks|sju|syv|åtte|ni|ti|elleve|tolv"
_RANKS = re.compile(
    rf"\bbeste?\b(?! mulig)|\bverste?\b|\bminst\b(?! (?:{_NUMBER_WORD}|\d|\{{|like|mulig))|\bminste (?:risiko|kostnad|utgift|ulempe)\w*|\b(?:koster|gir) mest\b|\b(?:størst|lengst|tyngst)\b|\b{_NO_SUPERLATIVE}\w{{2,}}(?:est|igst)e?\b|\bmest (?!mulig\b){_ADJECTIVE}\b"
    rf"|\b(?:bedre|verre) enn\b{_THAN_BEFORE}|\b(?:er|klart|mye|langt) (?:bedre|verre|dårligere)\b(?! enn\b)|\b{_COUNTS}\w+ere enn\b{_THAN_BEFORE}|\b(?:mer|mindre|færre|større|bedre|verre|lengre|\w+ere)(?: \w+){{1,2}} enn\b{_THAN_BEFORE}|\b(?:frem|fram)for\b"
    r"|\bstørste (?:nytte|effekt|gevinst|verdi|virkning|fordel)\w*"
    r"|\banbefal\w*|\btilrå\w*|\bbør\b|\bburde\b|\bvelg\b|\bforetrekk\w*|\bforetruk\w*|\b(?:fornuftig|hensiktsmessig|ønskelig) å\b"
    r"|\bløn(?:ner|ne|net|t|te) seg\b|\blønnsom\w*|\bsvarer seg\b|\bpeker seg ut\b|\butmerker seg\b"
    r"|\boverleg(?:en|ent|ne)\b|\bgunstig\w*|\bfordelaktig\w*|\bklok(?:t|e|ere)?\b|\blurt\b|\boptimal\w*|\bideelt\b|\bsuveren\w*|\bførstevalg\w*"
    r"|\b(?:bedre|god|godt|gode|ideell|ideelle|riktig|riktige|rett|rette|smart|smarte|fornuftig|fornuftige|naturlig|naturlige) (?:valg|løsning|alternativ|vei)\w*", re.IGNORECASE)
# A figure in words. A number word is a figure, whatever it counts ("fire sykepleiere", "fire måneder"); only what stands on the
# sheet itself may be counted ("de to valgene"). "en" is an article too, so it counts only before a measure of time.
_SMALL = "en|én|ett|to|tre|fire|fem|seks|sju|syv|åtte|ni|ti|elleve|tolv"
_LARGE = r"(?:tretten|fjorten|femten|seksten|sytten|atten|nitten|tjue|tyve|tretti|tredve|førti|femti|seksti|sytti|åtti|nitti)(?:en|én|ett|to|tre|fire|fem|seks|sju|syv|åtte|ni)?"
_ON_THE_SHEET = r"(?:(?:andre|ulike|første|siste) )?(?:valg|valgene|alternativer|alternativene|punkter|punktene|spørsmål|spørsmålene)\b"
_ORDINAL = "annen|annet|andre|tredje|fjerde|femte|sjette|sjuende|syvende|åttende|niende|tiende|ellevte|tolvte|\\w+ende"
_WORD_FIGURES = re.compile(
    rf"\b(?:prosent\w*|promille\w*|\w*hundre\w*|\w*tusen\w*|titall\w*|\w*million\w*|\w*milliard\w*|halvpart\w*|halvdel\w*|halvannen|halvannet|dusin\w*|\w*dobbel\w*|\w*doble\w*|\w*dobling\w*|halver\w*"
    rf"|(?:to|tre)?(?:to|tre|tredje|fire|fjerde|kvart|fem|femte|seks|sjette|sju|syv|sjuende|syvende|åtte|åttende|ni|niende|ti|tiende)de(?:l|ler|len|lene)|(?:{_SMALL}|{_LARGE}) av (?:{_SMALL}|{_LARGE})|{_LARGE}"
    rf"|(?:{_NUMBER_WORD})(?!\s+{_ON_THE_SHEET})|(?:{_NUMBER_WORD})(?:års|årig|måneders|ukers|dagers|timers)\w*"
    rf"|(?:én|(?<!under )(?<!med )ett)(?!\s+(?:{_ON_THE_SHEET}|og samme\b|av\b))|en (?:måned|uke|time)|et par"
    rf"|hvert? (?:{_ORDINAL})|annenhver|annethvert)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Figures:
    """Columns of one table of the build that a sheet may take a figure from, with what the draft does not say itself."""

    unit: str
    columns: tuple[str, ...]
    period: Callable[[Mapping[str, Any], Mapping[str, Any]], str | None]  # (row, the row of service_area_cost for its line) -> year
    ssb: Callable[[Mapping[str, Any]], str | None]                        # the row of service_area_cost -> the number of SSB's table
    title: str
    computed: bool = False  # worked out by this project from SSB's figures: a statement that rests on it is an analysis, not a fact


_ACCOUNTS, _PROJECTION = "KOSTRA-regnskapet for kommunen", "SSBs framskriving av befolkningen"
# A figure outside this list cannot stand in a sheet: its unit, its year and its source would not be known. A new table gets a line here.
FIGURES: dict[str, tuple[Figures, ...]] = {
    "service_area_cost_kommune": (
        Figures("1000 kr", ("gross", "net", "own_production", "purchased_production", "transfers", "user_fees", "operating_income"), lambda r, line: line.get("year"), lambda line: "12367", _ACCOUNTS),
        Figures("kr", ("net_kroner_per_resident", "net_kroner_per_user"), lambda r, line: line.get("year"), lambda line: "12367", _ACCOUNTS + ", delt på innbyggere eller brukere av prosjektet", computed=True),
        Figures("brukere", ("users",), lambda r, line: line.get("users_year"), lambda line: line.get("users_table"), "Brukere av tjenesten"),
        Figures("innbyggere", ("residents",), lambda r, line: line.get("residents_year"), lambda line: "07459", "Registrerte innbyggere"),
    ),
    "service_area_forecast_kommune": (
        Figures("innbyggere", ("residents",), lambda r, line: r["year"], lambda line: "14746", _PROJECTION),
        Figures("1000 kr", ("net_at_unchanged_cost_per_resident", "net_change"), lambda r, line: r["year"], lambda line: "12367", _ACCOUNTS + ", ganget med SSBs framskriving (tabell 14746) av prosjektet; ikke en prognose", computed=True),
    ),
}


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_day(value: Any) -> bool:
    try:
        return date.fromisoformat(value).isoformat() == value
    except (TypeError, ValueError):
        return False


def loose_digits(text: str) -> list[str]:
    """The digits of ``text`` that are neither a figure's place nor a date, a year, an age, an NOU or a place in a law."""
    return re.findall(r"\d[\d,.]*", _ALLOWED.sub(" ", _PLACE.sub(" ", text)))


def typed_figures(text: str) -> list[str]:
    """The figures a text holds itself, in digits or in words, where it should name one of the build's."""
    return loose_digits(text) + [m.group() for m in _WORD_FIGURES.finditer(_PLACE.sub(" ", text))]


# --- the form: what is wrong with the sheet itself -------------------------------------------------------------------

def _options(sheet: Mapping[str, Any]) -> Iterator[tuple[str, Any]]:
    yield "as_today", sheet["as_today"]
    if isinstance(sheet["options"], list):
        yield from ((f"options[{n}]", o) for n, o in enumerate(sheet["options"]))


def statements(sheet: Mapping[str, Any]) -> Iterator[tuple[str, Mapping[str, Any]]]:
    """(where, statement) for every claim of a sheet whose form holds, a draft or a row, in the order a reader meets them."""
    yield "headline", sheet["headline"]
    if sheet["who_decides"]:
        yield "who_decides", sheet["who_decides"]
    if sheet["decide_by"]:
        yield "decide_by", sheet["decide_by"]["statement"]
    yield from ((f"why_now[{n}]", s) for n, s in enumerate(sheet["why_now"]))
    for where, option in _options(sheet):
        yield f"{where}.what", option["what"]
        yield from ((f"{where}.points.{p}", option["points"][p]) for p in POINTS if option["points"][p] is not None)
        if option["weakest_point"]["why"] is not None:
            yield f"{where}.weakest_point", option["weakest_point"]["why"]
        yield f"{where}.against", option["against"]


def _loose_texts(sheet: Mapping[str, Any]) -> Iterator[tuple[str, str]]:
    """The texts that name no fact of their own: the question, the titles and what is not known. They may hold no figure."""
    yield "question", sheet["question"]
    for where, option in _options(sheet):
        yield f"{where}.title", option["title"]
        if option["field"] is not None:
            yield f"{where}.field", option["field"]
    for n, unknown in enumerate(sheet["unknowns"]):
        yield f"unknowns[{n}]", f"{unknown['unknown']} {unknown['would_change']}"


def _statement_faults(where: str, s: Any, facts: Mapping[str, Any], kinds: tuple[str, ...] = KINDS) -> Iterator[tuple[str, str]]:
    if not isinstance(s, Mapping) or set(s) != STATEMENT or not _text(s["text"]) or not isinstance(s["facts"], list) or not all(isinstance(f, str) for f in s["facts"]):
        yield "form", f"{where}: not a statement with kind, text and facts"
        return
    if s["kind"] not in kinds:
        yield "form", f"{where}: kind is {s['kind']!r}, not one of {', '.join(kinds)}"
    if not s["facts"]:
        yield "cites_nothing", where
    for name in s["facts"]:
        if name not in facts:
            yield "cites_nothing", f"{where}: {name!r} is not among the facts"
    figures = {n for n in s["facts"] if isinstance(facts.get(n), Mapping) and facts[n].get("from") == "build"}
    if strange := [n for n in _PLACE.findall(s["text"]) if n not in figures]:
        yield "form", f"{where}: the figure {strange[0]!r} is not among the statement's facts"
    if s["kind"] == "fakta" and any(isinstance(facts[n]["table"], str) and (f := _figures_of(facts[n])) and f.computed for n in figures if set(facts[n]) == FACTS["build"]):
        yield "form", f"{where}: a figure this project has worked out is an analysis, not a fact"
    told = s["kind"] == "fakta" and any(isinstance(facts.get(n), Mapping) and facts[n].get("from") == "source" for n in s["facts"])
    if not told and _RANKS.search(s["text"]):  # what an outside source recommends may be told, as a fact and with the source named
        yield "form", f"{where}: sets one option above the others"
    if typed_figures(s["text"]):
        yield "figure_typed_in", where


def _option_faults(where: str, option: Any, facts: Mapping[str, Any], today: bool) -> Iterator[tuple[str, str]]:
    if not isinstance(option, Mapping) or set(option) != OPTION or not _text(option["title"]) or not isinstance(option["points"], Mapping) \
            or not (option["field"] is None if today else _text(option["field"])):
        yield "form", f"{where}: not an option with {', '.join(sorted(OPTION))}"
        return
    points, weakest = option["points"], option["weakest_point"]
    yield from (("points", f"{where}: lacks {p}") for p in POINTS if p not in points)
    yield from (("points", f"{where}: has {p}, which the others have not") for p in sorted(set(points) - set(POINTS)))
    yield from _statement_faults(f"{where}.what", option["what"], facts, ("fakta", "analyse") if today else ("forslag",))
    yield from _statement_faults(f"{where}.against", option["against"], facts)
    for p in POINTS:
        if points.get(p) is not None:
            yield from _statement_faults(f"{where}.points.{p}", points[p], facts)
    law = points.get("law")
    if isinstance(law, Mapping) and isinstance(law.get("facts"), list) \
            and not any(isinstance(f, str) and isinstance(facts.get(f), Mapping) and facts[f].get("from") == "section" for f in law["facts"]):
        yield "no_section", f"{where}.points.law"
    if not isinstance(weakest, Mapping) or set(weakest) != {"point", "why"} or weakest["point"] not in POINTS:
        yield "weakest_point", f"{where}: names none of the points"
        return
    if weakest["point"] in points and points[weakest["point"]] is not None and (unknown := [p for p in POINTS if p in points and points[p] is None]):
        yield "weakest_point", f"{where}: {', '.join(unknown)} is not assessed, and {weakest['point']} is named as the weakest"
    if weakest["why"] is not None:
        yield from _statement_faults(f"{where}.weakest_point", weakest["why"], facts)
    elif points.get(weakest["point"]) is not None:
        yield "weakest_point", f"{where}: {weakest['point']} is assessed, and why it is the weakest is not said"


def are_passages(value: Any) -> bool:
    """Whether the words fit the form. Whether the source has them is not seen here: ``scripts/source_passages.mjs`` opens the source and looks."""
    return isinstance(value, list) and len(value) <= PASSAGES and all(
        _text(p) and SHORTEST_PASSAGE <= len(p) <= LONGEST_PASSAGE and p == " ".join(p.split()) and "…" not in p and "..." not in p for p in value)


def _fact_faults(name: str, fact: Any, region: str) -> Iterator[tuple[str, str]]:
    where = f"facts.{name}"
    kind = fact.get("from") if isinstance(fact, Mapping) else None
    if not isinstance(kind, str) or kind not in FACTS or set(fact) - ({"ssb"} if kind == "source" else set()) != FACTS[kind] or not _text(fact["statement"]):
        yield "form", f"{where}: not a fact from section, source or build"
        return
    if kind == "section":
        if not isinstance(fact["citations"], list) or not fact["citations"]:
            yield "cites_nothing", where
        elif not all(isinstance(c, Mapping) and "role" in c and c["role"] in (*ROLES, None) for c in fact["citations"]):
            yield "form", f"{where}: every citation has a role, one of {', '.join(ROLES)} or null"
    if kind == "source" and (not all(_text(fact[k]) for k in ("publisher", "title", "url")) or not fact["url"].startswith("https://")):
        yield "cites_nothing", f"{where}: a source has a publisher, a title and an address"
    if kind == "source" and not _is_day(fact["read_on"]):
        yield "form", f"{where}: read_on is not a day"
    if kind == "source" and not are_passages(fact["passages"]):
        yield "form", f"{where}: passages is a list of at most {PASSAGES} texts, each the source's own words, {SHORTEST_PASSAGE} to {LONGEST_PASSAGE} letters and unshortened; empty when we have none"
    if kind == "source" and "ssb" in fact and not ssbexact.is_look(fact["ssb"], fact["url"], region):
        yield "form", f"{where}: ssb names contents and years of the table at its address, for the sheet's own kommune and the country"
    if kind == "build" and (not _text(fact["table"]) or not _text(fact["column"]) or not isinstance(fact["key"], Mapping) or not fact["key"]):
        yield "form", f"{where}: a figure of the build is named by table, key and column"
    elif kind == "build" and _figures_of(fact) is None:
        yield "form", f"{where}: a sheet cannot take a figure from {fact['table']}.{fact['column']}"
    if kind != "source" and _RANKS.search(_QUOTED.sub(" ", fact["statement"])):
        yield "form", f"{where}: sets one option above the others"
    if _PLACE.findall(fact["statement"]) != ([_VALUE] if kind == "build" else []):
        yield "form", f"{where}: {{value}} stands once in the statement of a figure of the build, and nowhere else"
    # The words of a law may hold a number when they stand in quotation marks: they are looked up in the section.
    if typed_figures(_QUOTED.sub(" ", fact["statement"]) if kind == "section" else fact["statement"]):
        yield "figure_typed_in", where


def form_faults(sheet: Any) -> list[tuple[str, str]]:
    """What is wrong with the sheet itself, as (rule, where). A fault here stops the build; nothing in it depends on the night's data."""
    if not isinstance(sheet, Mapping):
        return [("marking", "not an object")]
    if faults := marking_faults(sheet):
        return [("marking", ", ".join(faults))]
    if set(sheet) - {"edited_on"} != FIELDS:
        extra, missing = sorted(set(sheet) - FIELDS), sorted(FIELDS - set(sheet))
        return [("form", "; ".join([*(f"the format has no field {k!r}" for k in extra), *(f"lacks {k}" for k in missing)]))]
    facts, out = sheet["facts"], []
    if not isinstance(facts, Mapping) or not facts:
        return [("cites_nothing", "facts")]
    if not all(isinstance(sheet[k], list) for k in ("why_now", "options", "unknowns")) or not _text(sheet["question"]):
        return [("form", "question is a text, and why_now, options and unknowns are lists")]
    if not (sheet["region_code"] is None or isinstance(sheet["region_code"], str) and re.fullmatch(r"\d{4}", sheet["region_code"])) \
            or not (sheet["service_area_id"] is None or _text(sheet["service_area_id"])):
        out.append(("form", "region_code is a kommune's four digits, and service_area_id the id of a service area, or null"))
    if sheet["instead_of"] is not None and not _text(sheet["instead_of"]):
        out.append(("form", "instead_of is the title of the matter in the kommune's summary that this sheet is about too, or null"))
    for name, fact in facts.items():
        out += _fact_faults(name, fact, str(sheet["region_code"]))
    out += _statement_faults("headline", sheet["headline"], facts)
    if isinstance(sheet["headline"], Mapping) and isinstance(sheet["headline"].get("text"), str) and len(sheet["headline"]["text"]) > LONGEST_HEADLINE:
        out.append(("form", f"headline: longer than {LONGEST_HEADLINE} characters"))
    if sheet["who_decides"] is not None:
        out += _statement_faults("who_decides", sheet["who_decides"], facts)
    by = sheet["decide_by"]
    if by is not None:
        if not isinstance(by, Mapping) or set(by) != {"date", "statement"} or not (by["date"] is None or _is_day(by["date"])):
            out.append(("form", "decide_by: not a date and a statement"))
        else:
            out += _statement_faults("decide_by", by["statement"], facts)
    if not 2 <= len(sheet["why_now"]) <= 3:
        out.append(("form", "why_now: two or three facts"))
    for n, s in enumerate(sheet["why_now"]):
        out += _statement_faults(f"why_now[{n}]", s, facts, ("fakta",))
    for where, option in _options(sheet):
        out += _option_faults(where, option, facts, where == "as_today")
    if len(sheet["options"]) < FEWEST_OPTIONS:
        out.append(("options", f"{len(sheet['options'])} besides as_today; at least {FEWEST_OPTIONS}"))
    elif len({o["field"].strip().lower() for o in sheet["options"] if isinstance(o, Mapping) and _text(o.get("field"))}) < 2:
        out.append(("options", "all from one field; at least two fields"))
    if not sheet["unknowns"] or not all(isinstance(u, Mapping) and set(u) == {"unknown", "would_change"} and all(map(_text, u.values())) for u in sheet["unknowns"]):
        out.append(("form", "unknowns: at least one, each with what is unknown and what it would change"))
    if out:
        return out
    out += [("figure_typed_in", where) for where, text in _loose_texts(sheet) if typed_figures(text) or _PLACE.search(text)]
    out += [("form", f"{where}: sets one option above the others") for where, text in _loose_texts(sheet) if _RANKS.search(text)]
    if not _text(sheet["sections_sha256"]):
        out.append(("form", "sections_sha256: the checksum of the cited sections' text"))
    if not any(facts[f]["from"] == "section" for f in _used(sheet)):
        out.append(("no_section", "no claim rests on a section of a law"))
    if bool(sheet["figures_sha256"]) != any(facts[f]["from"] == "build" for f in _used(sheet)):
        out.append(("form", "figures_sha256 is given when the sheet rests on figures of the build, and is null when it does not"))
    return out


def _used(sheet: Mapping[str, Any]) -> list[str]:
    """The facts the claims name, in the order a reader meets them. A fact no claim names is not taken along."""
    return list(dict.fromkeys(f for _, s in statements(sheet) for f in s["facts"]))


# --- tonight's data: whether the sheet still holds ----------------------------------------------------------------------

def written(value: float, unit: str) -> str:
    """A figure as it stands in a text: money and shares with their unit, a count of people as the number alone."""
    def number(n: float, decimals: int = 0) -> str:
        return f"{n:,.{decimals}f}".replace(",", NBSP).replace(".", ",").replace("-", "−")

    if unit == "1000 kr":
        return f"{number(value / 1e6, 1)}{NBSP}milliarder kroner" if abs(value) >= 1e6 else f"{number(value / 1e3, 1)}{NBSP}millioner kroner"
    return f"{number(value)}{NBSP}kroner" if unit == "kr" else number(value)


def fingerprint(values: Mapping[str, float]) -> str:
    """One hash of the figures the model read, so that the file can say which they were without holding any of them.

    A whole float is the same figure as the integer, as in ``kommunebrief.fingerprint``: every column of ``FIGURES`` is an integer
    in the build, and a ``real`` column or an export may give 7 back as 7.0."""
    plain = {name: int(v) if isinstance(v, float) and v.is_integer() else v for name, v in values.items()}
    return hashlib.sha256("\n".join(f"{name}={plain[name]!r}" for name in sorted(plain)).encode()).hexdigest()


def sections_fingerprint(sections: Mapping[str, Mapping[str, Any]]) -> str:
    """One hash of the words of every section the sheet cites. A quote covers only itself; this covers the whole section."""
    return hashlib.sha256("\n".join(f"{k}={' '.join((sections[k]['text'] or '').split())}" for k in sorted(sections)).encode()).hexdigest()


def cited_sections(sheet: Mapping[str, Any], sources: Sources) -> tuple[dict[str, Mapping[str, Any]], list[tuple[str, str]]]:
    """Every section the sheet cites, by id, and each citation that leads to none, as (fact, reason). ``check`` counts the same ones."""
    cited: dict[str, Mapping[str, Any]] = {}
    missing: list[tuple[str, str]] = []
    for name in _used(sheet):
        for citation in sheet["facts"][name]["citations"] if sheet["facts"][name]["from"] == "section" else ():
            keys, why = sources.resolve({k: v for k, v in citation.items() if k != "role"})
            cited |= {k: sources.sections[k] for k in keys}
            missing += [(name, why)] if why else []
    return cited, missing


def _figures_of(fact: Mapping[str, Any]) -> Figures | None:
    return next((f for f in FIGURES.get(fact["table"], ()) if fact["column"] in f.columns), None)


def _figure(fact: Mapping[str, Any], tables: Mapping[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    """The figure a fact points at in the build, with its unit, its year and its source, or the reason there is none."""
    if fact["table"] not in tables:
        return None, "table_not_in_build"
    table, rows = tables[fact["table"]]
    if set(fact["key"]) != set(table.key):
        return None, "not_the_key_of_the_table"
    row = next((r for r in rows if all(r[k] == v for k, v in fact["key"].items())), None)
    if row is None or row.get(fact["column"]) is None:
        return None, "figure_not_in_build"
    kind = _figures_of(fact)
    line = next((r for r in tables["service_area_cost"][1] if r["id"] == row["cost_id"]), {}) if "service_area_cost" in tables else {}
    period, ssb = kind.period(row, line), kind.ssb(line)
    if not period or not ssb:
        return None, "figure_without_a_year_or_a_source"
    number = str(ssb).rsplit(":", 1)[-1]
    today = row if fact["table"] == "service_area_cost_kommune" else next(
        (r for r in tables.get("service_area_cost_kommune", (None, ()))[1] if r["region_code"] == row["region_code"] and r["cost_id"] == row["cost_id"]), {})
    return {"publisher": "SSB", "title": f"Tabell {number}: {kind.title}", "url": STATBANK + number,
            "figure": {"table": fact["table"], "key": dict(fact["key"]), "column": fact["column"], "value": row[fact["column"]], "unit": kind.unit, "period": str(period)},
            "exact": ssbexact.parts_of(fact["table"], fact["column"], row, line, today)}, None


def grounds_now(sheet: Mapping[str, Any], tables: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The figures a sheet rests on as this build has them, also when the sheet itself no longer fits and is left out (issue #470).

    Whoever kept a decision made on the sheet can then see which figure has moved. Only the figures and the sentence each stands
    in, with the table, the column and the key that say which figure it is; nothing the sheet concludes from them."""
    rows = []
    for name in _used(sheet):
        fact = sheet["facts"][name]
        found = _figure(fact, tables)[0] if fact["from"] == "build" else None
        if found:
            value, unit = found["figure"]["value"], found["figure"]["unit"]
            rows.append({"id": name, "statement": fact["statement"].replace("{value}", written(value, unit)), "value": value,
                         **{k: found["figure"][k] for k in ("table", "column", "key", "period")}, "title": found["title"], "url": found["url"]})
    return rows


def check(sheet: Mapping[str, Any], sources: Sources, tables: Mapping[str, Any], service_areas: set[str]) -> tuple[dict[str, Any] | None, list[str]]:
    """``(row, [])`` for a sheet that may be shown, or ``(None, reasons)``. It is taken whole or not at all.

    ``sheet`` is one ``form_faults`` finds nothing wrong with. ``tables`` is name -> (table, rows) of the build so far.
    """
    reasons: list[str] = []
    facts: dict[str, dict[str, Any]] = {}
    cited: dict[str, dict[str, Any]] = {}  # fact -> the sections it cites, by id
    values: dict[str, float] = {}
    places: dict[str, str] = {}
    for name in _used(sheet):
        fact, made = sheet["facts"][name], {"id": name, "from": sheet["facts"][name]["from"], "sections": [], "figure": None, "read_on": None, "exact": [], "passages": []}
        if fact["from"] == "section":
            citations = [{k: v for k, v in c.items() if k != "role"} for c in fact["citations"]]
            row, why = check_claim({"text": fact["statement"], "citations": citations}, sources, sheet["written_on"])
            reasons += [f"{w}: {name}" for w in why]
            if row is None or why:
                continue
            cited[name] = {c["section_id"]: sources.sections[c["section_id"]] for c in row["citations"]}
            roles = {key: c["role"] for c, bare in zip(fact["citations"], citations, strict=True) for key in sources.resolve(bare)[0]}
            first = row["citations"][0]
            made |= {"statement": row["text"], "publisher": "Lovdata", "title": f"{sources.titles((first['document_id'],))} § {first['number']}",
                     "url": sources.sections[first["section_id"]].get("lovdata_url"), "sections": [{**c, "role": roles[c["section_id"]]} for c in row["citations"]]}
        elif fact["from"] == "build":
            found, why_not = _figure(fact, tables)
            if found is None:
                reasons.append(f"{why_not}: {name}")
                continue
            values[name] = found["figure"]["value"]
            places[name] = written(values[name], found["figure"]["unit"])
            made |= {"statement": fact["statement"].replace("{value}", places[name]), **found}
        else:
            made |= {k: fact[k] for k in ("statement", "publisher", "title", "url", "read_on", "passages")} | {"exact": [ssbexact.looked_at(fact["ssb"], fact["url"])] if "ssb" in fact else []}
        facts[name] = made
    if not any(sheet["facts"][n]["from"] == "build" and n not in values for n in _used(sheet)) and values and (now := fingerprint(values)) != sheet["figures_sha256"]:
        reasons.append(f"figures_changed: {now}")
    everything = {k: s for of_fact in cited.values() for k, s in of_fact.items()}
    if all(n in cited for n in _used(sheet) if sheet["facts"][n]["from"] == "section") and (words := sections_fingerprint(everything)) != sheet["sections_sha256"]:
        reasons.append(f"sections_changed: {words}")
    if sheet["service_area_id"] is not None and sheet["service_area_id"] not in service_areas:
        reasons.append("service_area_not_in_build")
    if not reasons:  # what the words say of the law is held against the sections named beside them
        for where, s in statements(sheet):
            own = {k: x for f in s["facts"] for k, x in cited.get(f, {}).items()}
            reasons += [f"{w}: {where}" for w in _law_faults(s["text"], own, sources, any(facts[f]["from"] == "source" for f in s["facts"]))]
        for where, text in _loose_texts(sheet):
            reasons += [f"{w}: {where}" for w in _law_faults(text, everything, sources, False)]
    if reasons:
        return None, list(dict.fromkeys(reasons))

    def said(s: Mapping[str, Any] | None) -> dict[str, Any] | None:
        return None if s is None else {"kind": s["kind"], "text": _PLACE.sub(lambda m: places[m.group(1)], s["text"]), "facts": list(s["facts"])}

    def option(o: Mapping[str, Any]) -> dict[str, Any]:
        return {"title": o["title"], "field": o["field"], "what": said(o["what"]), "points": {p: said(o["points"][p]) for p in POINTS},
                "weakest_point": {"point": o["weakest_point"]["point"], "why": said(o["weakest_point"]["why"])}, "against": said(o["against"])}

    made_by = {k: sheet["generated_by"][k] for k in ("model", "version")}
    by = sheet["decide_by"]
    return {"id": sheet["id"], "region_code": sheet["region_code"], "service_area_id": sheet["service_area_id"], "written_on": sheet["written_on"],
            "generated_by": made_by, "review_status": REVIEW_STATUS, "edited_on": sheet.get("edited_on"), "mark": mark("proposal", made_by, sheet["written_on"], sheet.get("edited_on")), "question": sheet["question"], "instead_of": sheet["instead_of"],
            "headline": said(sheet["headline"]),
            "who_decides": said(sheet["who_decides"]), "decide_by": None if by is None else {"date": by["date"], "statement": said(by["statement"])},
            "why_now": [said(s) for s in sheet["why_now"]], "as_today": option(sheet["as_today"]), "options": [option(o) for o in sheet["options"]],
            "unknowns": [{k: u[k] for k in ("unknown", "would_change")} for u in sheet["unknowns"]], "facts": list(facts.values())}, []


def _law_faults(text: str, cited: Mapping[str, Any], sources: Sources, outside: bool) -> list[str]:
    """``modeltext.text_faults`` for a text that cites a section or names a law; words about anything else are not about the law."""
    if not cited and not sources.mentions(text) and not re.search(r"[«»\"“”]", text):
        return []
    return text_faults(text, cited, sources, outside)
