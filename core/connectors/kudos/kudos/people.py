"""Paragraphs that seem to name a private person are left out, and counted (AGENTS.md, rule 3; issue #574).

The ministry's remarks seldom name anyone: a party in a case, an author of a textbook, a member of a committee. The test is a
given name followed by a word with a capital. It lets bodies, places and foreign words through, and cannot promise to catch a
rare given name or a surname alone.
"""

from __future__ import annotations

import re

GIVEN_NAMES = frozenset("""
aage adam agnes aksel aleksander alexander alf alice ali amalie anders andreas ane anette anita ann anna anne annette anniken anton antonio are arild arne arnfinn arnt arve asbjørn ask asle aslak
astrid atle aud audun axel beate bente berit bernt bertil birger birgit birgitte birgitta bjarne bjørg bjørn bodil børge børre brit britt camilla carina carl carsten caroline cathrine cecilie charlotte christian
christin christina christine christoffer christopher dag dagfinn dagny daniel david ebba edel edith edvard edvin egil eilert eilif einar eirik eivind elin elisabeth elise ella ellen else emil emilie
emma endre erik erika erlend erling ernst espen eva even eystein fatima finn frank fred fredrik frida fridtjof frode gabriel gaute geir georg gerd gisle grete grethe gro gry gudmund gudrun gunhild gunnar gunn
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


def names_a_person(text: str) -> bool:
    return any(found[1].lower() in GIVEN_NAMES and not _NO_PERSON.match(text, found.start()) for found in _PAIR.finditer(text))
