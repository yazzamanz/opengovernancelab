"""Who a law says supervises, read from the words of its sections. A program reads this; nobody has checked it, and ``om.json`` says so."""

from __future__ import annotations

import re
from typing import Any

from .common import tail

# A body, and the words a law uses for it, earlier names included.
BODIES = (
    ("Statsforvalteren", r"statsforvaltar?e?n\b|statsforvalteren|fylkesmannen"),
    ("Statens helsetilsyn", r"statens helsetilsyn"),
    ("Mattilsynet", r"mattilsynet"),
    ("Arbeidstilsynet", r"arbeidstilsynet"),
    ("Finanstilsynet", r"finanstilsynet"),
    ("Datatilsynet", r"datatilsynet"),
    ("Forbrukertilsynet", r"forbrukertilsynet"),
    ("Konkurransetilsynet", r"konkurransetilsynet"),
    ("Utdanningsdirektoratet", r"utdanningsdirektoratet"),
    ("Helsedirektoratet", r"helsedirektoratet"),
    ("Miljødirektoratet", r"miljødirektoratet"),
    ("Fiskeridirektoratet", r"fiskeridirektoratet"),
    ("Landbruksdirektoratet", r"landbruksdirektoratet"),
    ("Arbeids- og velferdsdirektoratet", r"arbeids- og velferds(?:direktoratet|etaten)"),
    ("Direktoratet for samfunnssikkerhet og beredskap", r"direktoratet for samfunns(?:sikkerhet|tryggleik) og beredskap"),
    ("Direktoratet for byggkvalitet", r"direktoratet for byggkvalitet"),
    ("Direktoratet for medisinske produkter", r"direktoratet for medisinske produkt\w*|statens legemiddelverk"),
    ("Direktoratet for strålevern og atomsikkerhet", r"direktoratet for strålevern og atom\w+|statens strålevern"),
    ("Direktoratet for høyere utdanning og kompetanse", r"direktoratet for høyere utdanning og kompetanse"),
    ("NOKUT", r"\bnokut\b|nasjonalt organ for kvalitet i utdanningen"),
    ("Reguleringsmyndigheten for energi", r"reguleringsmyndigheten for energi"),
    ("Norges vassdrags- og energidirektorat", r"norges vassdrags- og energidirektorat|\bnve\b"),
    ("Havindustritilsynet", r"havindustritilsynet|petroleumstilsynet"),
    ("Sokkeldirektoratet", r"sokkeldirektoratet|oljedirektoratet"),
    ("Statens vegvesen", r"statens vegvesen|vegdirektoratet"),
    ("Statens jernbanetilsyn", r"statens jernbanetilsyn"),
    ("Luftfartstilsynet", r"luftfartstilsynet"),
    ("Sjøfartsdirektoratet", r"sjøfartsdirektoratet"),
    ("Kystverket", r"kystverket"),
    ("Nasjonal kommunikasjonsmyndighet", r"nasjonal kommunikasjonsmyndi\w+"),
    ("Medietilsynet", r"medietilsynet"),
    ("Lotteri- og stiftelsestilsynet", r"lotteri- og stiftelsestilsynet|lotteritilsynet|stiftelsestilsynet"),
    ("Skatteetaten", r"skattekontoret|skatteetaten|skattedirektoratet"),
    ("Tolletaten", r"tolletaten|tollmyndighetene|tolldirektoratet"),
    ("Politiet", r"\bpolitiet\b|politidirektoratet"),
    ("Kartverket", r"kartverket"),
    ("Riksantikvaren", r"riksantikvaren"),
    ("Nasjonalarkivet", r"nasjonalarkivet|riksarkivaren|arkivverket"),
    ("Husbanken", r"husbanken"),
    ("Digitaliseringsdirektoratet", r"digitaliseringsdirektoratet"),
    ("Domstoladministrasjonen", r"domstoladministrasjonen"),
    ("Advokattilsynet", r"advokattilsynet|tilsynsrådet for advokatvirksomhet"),
    ("Likestillings- og diskrimineringsombudet", r"likestillings- og diskrimineringsombudet"),
    ("Fylkeskommunen", r"fylkeskommunen\b"),
    ("Kommunen", r"\bkommunen\b|\bkommunene\b"),
    ("Departementet", r"\bdepartementet\b"),
    ("Kongen", r"\bkongen\b"),
)
BODY = [(name, re.compile(words, re.I)) for name, words in BODIES]
SUPERVISES = re.compile(
    r"\b(?:skal |kan |skal også |)(?:føre|fører|førar|utøve|utøver|har|ha) (?:\w+ ){0,4}?tilsyn(?:et)?\b(?! av | hos lege)"
    r"|\ber (?:\w+ ){0,3}?(?:tilsynsmyndighet|tilsynsorgan|tilsynsmyndigheit)\b"
    r"|\btilsyn(?:et)? .{0,90}? (?:føres|førast|utøves|utføres) av\b", re.I)
# Words between the body and "fører tilsyn" that say somebody else does it, or that it is not decided.
SOMEBODY_ELSE = re.compile(r"for å|hvem|kven|personan|personer|utpe|oppn|peik|treng|krev|gi |bestem|fastset|\bom\b|\bnår\b|\bsom\b(?! uavhengig)|departementet", re.I)
OVER_KOMMUNER = re.compile(r"kommunen(?:e)?s |kommunan?es |kommunal|fylkeskommunen", re.I)
AND = re.compile(r"\s*(?:,|og|eller|samt|og/eller)\s*")
LONGEST_SENTENCE, LONGEST_QUOTE, MOST_FOR_A_DOCUMENT = 900, 420, 14


def _named(text: str) -> list[tuple[int, int, str]]:
    return sorted((m.start(), m.end(), name) for name, words in BODY for m in words.finditer(text))


def _bodies(sentence: str, found: re.Match[str]) -> list[str]:
    """The bodies that supervise in this sentence. They stand right after "føres av", or right before "fører tilsyn", with nothing but "og" between them."""
    if re.search(r"\bav$", found[0]):
        near = sentence[found.end():found.end() + 110]
        named = _named(near)
        if not named or named[0][0] >= 6:
            return []
        chosen = named[:1] + [body for i, body in enumerate(named[1:]) if AND.fullmatch(near[named[i][1]:body[0]])]
    else:
        near = sentence[max(0, found.start() - 190):found.start()]
        named = _named(near)
        if not named:
            return []
        between = near[named[-1][1]:]
        if len(between) > 75 or SOMEBODY_ELSE.search(between):
            return []
        chosen = named[-1:]
        for body in reversed(named[:-1]):
            if not AND.fullmatch(near[body[1]:chosen[0][0]]):
                break
            chosen.insert(0, body)
    return list(dict.fromkeys(name for _, _, name in chosen))


def supervisors_in(sections: list[dict[str, Any]]) -> list[list[Any]]:
    """``[bodies, section number, section id in the document, the sentence, whether the supervision is of kommuner]``, for the sections in force."""
    out: list[list[Any]] = []
    for section in sections:
        if section["status"] != "in_force" or "ilsyn" not in (section["text"] or ""):
            continue
        for sentence in re.split(r"(?<=[.!?])\s+(?=[A-ZÆØÅ(])|\n", section["text"]):
            found = SUPERVISES.search(sentence)
            if not found or len(sentence) > LONGEST_SENTENCE:
                continue
            bodies = _bodies(sentence, found)
            if bodies and bodies != ["Kongen"]:
                out.append([bodies, section["number"], tail(section["id"]), sentence.strip()[:LONGEST_QUOTE], bool(OVER_KOMMUNER.search(sentence[found.end():]))])
    return out[:MOST_FOR_A_DOCUMENT]
