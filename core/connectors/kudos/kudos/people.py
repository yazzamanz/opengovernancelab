"""Paragraphs that seem to name a private person are left out, and counted (AGENTS.md, rule 3; issue #574).

The ministry's remarks seldom name anyone: a party in a case, an author of a textbook, a member of a committee. The test is a
given name followed by a word with a capital, or a party in a case, in one of the forms cases are cited in (``_FORMS``). It
lets bodies, places and foreign words through, and cannot promise to catch a rare given name or a surname alone.

**A name in the place of a party is taken for a person's unless ``_NO_PRIVATE_PARTY`` has it.** That list holds states, bodies,
companies, trade marks and places, so no private name has to stand in this file. A company it lacks is held back until someone
has read it and added it. Letters alone ("A mot Norge", "I.M. mot Frankrike") name nobody. Authors of published works are not
looked for here (issue #656). The official title of a statute stays whole (``_STATUTE_TITLE``). Committees' recommendations (the connector ``stortinget``) are held to the same rule.
"""

from __future__ import annotations

import re

GIVEN_NAMES = frozenset("""
aage adam agnes aksel aleksander alexander alf alice ali amalie anders andreas ane anette anita ann anna anne annette anniken anton antonio are arild arne arnfinn arnt arve asbjørn ask asle aslak
astrid atle aud audun axel beate bente berit bernt bertil birger birgit birgitte birgitta bjarne bjørg bjørn bodil børge børre brit britt camilla carina carl carsten caroline cathrine cecilie charlotte christian
christin christina christine christoffer christopher dag dagfinn dagny daniel david ebba edel edith edvard edvin egil eilert eilif einar eirik eivind elin elisabeth elise ella ellen else emil emilie
emma endre erik erika erlend erling ernst espen eva even eystein faraj fatima finn frank fred fredrik frida fridtjof frode gabriel gaute geir georg gerd gisle grete grethe gro gry gudmund gudrun gunhild gunnar gunn
guri guro gustav guttorm halvard halvor hanna hanne hans harald hassan hedda hege heidi helene helga helge henning henriette henrik henry herman hilde hildegunn hugo håkon håvard ida inga inge ingeborg ingebrigt inger ingrid
ingunn ingvar ingvild irene isak ivar iver jacob jakob james jan janne jannicke jarl jarle jean jens jeanette jo joakim johan johanne john johnny johs jon jonas jonny jorunn josef jostein julie jørgen jørn kai kaja kare kari
karin karl karsten kathrine katrine ketil kim kirsten kirsti kjell kjersti kjetil klara klaus knut konrad kristian kristin kristina kristine kristoffer kurt kåre lars lasse laila leif lene leiv lill lillian linda line linn lisa
lisbeth lise liv live magne magnhild magnus maja malin marcus margrethe margrete mari maria mariann marianne marie marit marius markus marta marte martha martin mary mathias mats may merete mette michael mia mikael mikkel mohamed mohammad
mohammed monica morten nicolai niels nils nina nora oda odd oddbjørn oddvar ola olaf olav ole oline omar oscar oskar otto ottar paal patrick patrik paul peder per pernille peter petra petter philip pia preben pål ragnar
ragnhild ragna randi rebecca reidar reidun richard robert robin roald rolf ronny rune runar ruth sara sebastian selma sidsel sigbjørn sigmund signe sigrid sigurd sigve silje silvia simen simon siri siv sofie solveig
sondre steffen stein steinar sten stian stig stine sturla susanne svein sven sverre synne synnøve syver tarjei terje thea theodor thomas thor thorbjørn thorleif thorstein tina tom tommy tone tony tor torbjørn tord tore torfinn torgeir torgrim
torhild torill toril torkel torleif torstein torunn tove trine trond trude trygve turid tuva ulf ulrik unn unni vegard vibeke vidar viggo vigdis viktor vilde vivian walter william yngvar yngve yngvild yusuf øistein ørjan
øystein øyvind åge åse åshild ådne åsmund
""".split())
# A given name with a capital word or an initial after it; the lookahead lets "Se Kari Testesen" be tried at each word.
_PAIR = re.compile(r"\b([A-ZÆØÅ][a-zæøåéüö]+)(?=(?:[ -](?:[A-ZÆØÅ]\.|[A-ZÆØÅ][a-zæøåéüö]+)))")
_NO_PERSON = re.compile(r"Jan Mayen|Peter I\b|Hans Majestet|Hans Kongelige|Henrik Ibsen|Per (?:[A-ZÆØÅ]\w+ )?(?:januar|desember)")

_STATES = ("Australia|Belgia|Bosnia|Bulgaria|Danmark|Det forente|Estland|Finland|Frankrike|Hellas|Herzegovina|Irland|Island|Italia|Kongeriket|Kroatia|Kypros|Latvia|Liechtenstein|Litauen|Luxembourg|Malta|Moldova|"
           "Montenegro|Nederland|Nord-Makedonia|Noreg|Norge|Polen|Portugal|Romania|Russland|Serbia|Slovakia|Slovenia|Spania|Storbritannia|Sveits|Sverige|Tsjekkia|Tyrkia|Tyskland|Ukraina|Ungarn|Østerrike|"
           "Austria|Belgium|Croatia|Cyprus|Denmark|Estonia|France|Germany|Greece|Hungary|Iceland|Ireland|Italy|Lithuania|Netherlands|Norway|Poland|Russia|Spain|Sweden|Switzerland|Turkey|Ukraine|United")
_BODIES = (r"ESA|EFTAs?|Commission|Council|Parliament|Kommisjonen|Rådet|Staten|Statens|Rechnungshof|Verein|Riksrevisjonen|Høyesterett|Høgsterett|Høyre|Venstre|Rødt|Sosialistisk|"
           r"(?i:[^\W\d]*(?:departement(?:et)?|direktorat(?:et)?|domstol(?:en)?|forbund(?:et)?|forening(?:en)?|kommunen?|mannen|nemnda|ombud(?:et)?|organ(?:et)?|parti(?:et)?|retten|rådet|tilsynet|tinget|tjenesten|verket))")
# Companies and trade marks in cases before the European courts and Høyesterett, and what a case is named after when it is a place, a ship or a rule.
_COMPANIES = ("Actif|Adidas|Airtours|Allseas|Anheuser-Busch|Arthur et Félicie|Bernh. Larsen Holding|Bilka|Bio ID|Biomild|Burhøns|Den Blue Engel|Boehringer Ingelheim|Bristol Myers Squibb|Canal Digital|Canon|Celltech|Chevy|Céline|"
              "ConocoPhillips|Cura-Anlagen|Danske Bank|Das Prinzip der Bequemlichkeit|Det Møller|Develey|Diesel|Dior|Doublemint|Dyson|Fastweb|Finance Credit|Fincas Tarragona|Gerolsteiner Brunnen|Gillette|Gjensidige|Gourmet|Groenveld|"
              "Hartwall|Hauck|Heidelberger Bauchemie|Henkel|Impala|Jernbanebetenkningen|La Mer Technology|Le Chef DE CUISINE|Leidseplein Beheer|Levi Strauss|Libertel|Linde|Lindt|L‘Oréal|Malaysia Dairy|Matratzen Concord|Max Manus|Merck|Minimax|Paranova|Peak Holding|Pedagogisk-Psykologisk Distriktssenter|"
              "Philips|Postkantoor|Rolex|Sabel|Safariland|Sebago|Selsøyvik Havbruk|Senior|Shell|Shield Mark|Søtt & Salt|Tine|Tre Traktörer|Upjohn|Van Doren|Vitafruit|Windsurfing Chiemsee|Zino Davidoff")
_PLACES = "Bremanger|Dublin|Eigersund|Elverum|Engebø|Fosen|Fusa|Kamskjell|Korssjøfjell|Kårstø|Mortensrud|Selbu|Storskog|Sunnfjord|Tampa|Torghatten|Vangestadmyra|World Trade|Østmarka"
_CASE_WORD = r"(?:saken|saka|sakene|dommen|dommene|kjennelsen|avgjørelsen)"
_NO_PRIVATE_PARTY = re.compile(rf"(?<!\w)(?:{_STATES}|{_BODIES}|{_COMPANIES.replace('.', '[.]')}|{_PLACES})(?=\W|$|s?{_CASE_WORD}\b)")
# What is done against someone, and words that open a sentence before a case: "Etterretningsaktivitet mot Norge", "Sak C-1/02".
_NO_NAME = re.compile(r"(?:\w*(?:aktivitet|virksomhet|angrep|handling|trussel|trusler|truslene|avgjørelse|direktiv|dom|forbud|forordning|klage|krav|sak|saker|søksmål|tiltak)|kamp|krig|vern)(?:en|er|et|ene|a)?|Case|Cases|Court|Se|Rt|Rundskriv|Første",
                      re.IGNORECASE)

# Allowed: the official title of a statute, law 2023-06-09-26, as Lovdata gives it. The title names a person, so the name's place is left open here and
# the name is not repeated; the same name anywhere else is held back like any other.
_STATUTE_TITLE = re.compile(
    r"Lov om informasjonstilgang m\.m\. for det uavhengige utvalget som skal granske straffesaken mot [^\W\d_]+ [^\W\d_]+ i Baneheia-saken "
    r"og foreta en gjennomgang av Kommisjonen for gjenopptakelse av straffesaker \(Baneheia-utvalget\)")

_CAPITAL = "[A-ZÀ-ÖØ-ÞČĆŠŽ]"
_NAME = rf"{_CAPITAL}[^\W\d_]+(?:-{_CAPITAL}[^\W\d_]+)*"
_OTHERS = r"(?: (?:m\. ?fl\.|med flere|og andre|and others|and Others))?"
_NUMBER = r"\d{1,4} ?/ ?\d\d(?!\d)"
_EU_NUMBER = rf"(?<![\w/])[CTEF] ?[-–‑]? ?{_NUMBER}(?: P\b)?"
_AFTER_NUMBER = r"(?:,? \d{1,2}\. [a-z]+ \d{4})?[ ,(«\"–-]{1,4}"
_DECISION = r"\b(?:Rt\.? ?\d{4},? (?:s\.?|side) ?\d+|Rt-\d{4}-\d+|HR-\d{4}-\d+-[A-Z]+)"
_FORMS = tuple(re.compile(form) for form in (
    rf"\b(?P<x>{_NAME}){_OTHERS} (?:mot|v\.?|vs\.?|versus) (?:staten\b|(?:the )?(?P<y>{_NAME}))",  # "Testesen mot Norge", "Testesen mot Prøvesen", "Testesen v. Estonia"
    rf"{_EU_NUMBER}{_AFTER_NUMBER}(?P<x>{_NAME})",  # "C-1/02 Testesen"; companies are cited the same way
    rf"\b[Ss]ak(?:en|ene|er)? (?:nr\.? )?{_NUMBER}(?:(?:,| og| til) {_NUMBER})*{_AFTER_NUMBER}(?P<x>{_NAME})",  # "sak 1/86 (Testesen)", from when the number had no letter
    rf"\b(?P<x>{_NAME}){_OTHERS},? \(?(?:{_EU_NUMBER}|{_NUMBER}(?! ?[-/]))",  # "Testesen 33/89"
    rf"\b(?P<x>{_NAME})[»”\"]?-(?:{_CASE_WORD}|paragrafen)\b",  # "Testesen-saken"
    rf"(?<=[\da-zæøå,(«\"] )[(«\"]?(?!(?i:\w*(?:[ei]gedom|eiendom|sjukdom|sykdom|ungdom|rettsdom|voldgiftsdom)men\b))(?P<x>[A-ZÆØÅ][a-zæøåéüö]{{2,}}?)s?(?:saken|saka|dommen)\b",  # "Testesensaken"
    rf"\b(?:[Ss]aken|[Ss]aka|[Ss]akene|[Dd]ommen|[Kk]lagen) [«\"(]?(?P<x>{_NAME})",  # "saken Testesen"
    rf"\b(?:[Ss]ak(?:en|a)?|[Dd]om(?:men)?|[Kk]lagen?) (?:mot|mellom|anlagt av) (?P<x>{_NAME})",  # "saken mot Testesen"
    rf"\b[Tt]he (?P<x>{_NAME})(?:[’']s)? (?:[Cc]ase|[Jj]udge?ment)\b|\b[Cc]ase of (?P<y>{_NAME})",  # "the Testesen case"
    rf"{_DECISION},? \([«\"]?(?P<x>{_NAME})",  # "Rt. 2001 s. 1 (Testesen)", "HR-2020-1-A (Testesen)", "Rt-2001-1 (Testesen)"
))
# "klagen Kari Testesen i 1997 fremmet mot Norge"
_COMPLAINT = re.compile(r"\b(?:klagen|klager|klageren|saksøker|saksøkeren) [A-ZÆØÅ][a-zæøåéüö]+ [A-ZÆØÅ][a-zæøåéüö]+")


def parties(text: str) -> frozenset[str]:
    """The names that stand in the place of a private party in a case."""
    text = _STATUTE_TITLE.sub("…", text)
    others = [found.span() for found in _NO_PRIVATE_PARTY.finditer(text)]
    out = set()
    for form in _FORMS:
        for found in form.finditer(text):
            if _NO_NAME.fullmatch(found["x"] or ""):
                continue
            for side, name in found.groupdict().items():
                at = found.start(side)
                if name and not name.isupper() and not any(start <= at < end for start, end in others):
                    out.add(name)
    return frozenset(out)


def names_a_person(text: str, allowed: re.Pattern[str] | None = None) -> bool:
    """Whether a text seems to name a private person. ``allowed`` matches whole names that may stand, but not in the place of a party in a case."""
    if _COMPLAINT.search(text) or parties(text):
        return True
    rest = _STATUTE_TITLE.sub("…", text)
    rest = allowed.sub("…", rest) if allowed else rest
    return any(found[1].lower() in GIVEN_NAMES and not _NO_PERSON.match(rest, found.start()) for found in _PAIR.finditer(rest))
