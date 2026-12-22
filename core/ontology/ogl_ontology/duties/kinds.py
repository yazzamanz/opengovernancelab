"""What kind of duty a marked sentence states, and where in the result chain it steers (issue #271).

The duty reader (``ogl_ontology.duties``) marks sentences whose words may put a duty on a kommune. This reader gives each
such sentence one ``kind`` and one ``chain_level``, by written rules over the words of the sentence. No model is asked.
A sentence no rule reads is ``unknown``; so is one where the words that were marked do not state a duty at all
("for at kommunen skal kunne …").

The kinds are the SKOS list in ``data/duty_kinds.json``, after the order of instruments in the report by Lund & Co and
BDO for KS (2024). The levels are DFØ's (report 2024:11): ``input`` steers what goes in (people, competence), ``activity``
how the work is done, ``service`` what comes out. The report names two instruments by the state's side of them, and here
they are the kommune's: ``supervision`` is a duty on the kommune to supervise others, ``appeal`` a duty to deal with an
appeal. The state's own supervision of kommuner is another list (``ogl_ontology.supervision``).

**The rules.** The verb of the duty is the first verb the rules know after the marked words, and what it is done to is
read in the words that follow (``_kind``). The first rule that fits gives the kind, and a narrow one stands before a wide
one, so "skal sørge for at det blir utarbeidet reguleringsplan" is a plan and not a task. The level follows from the kind,
but for a task and a right: they are ``service`` when the words name something people or others get, and else ``unknown``.

How often the kinds are right is counted in ``core/ontology/lab/run_duty_kind_test.py``. To say what kind a duty is, is a
legal judgement, and no lawyer has judged a sentence.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any

METHOD = "kind_of_duty_by_words"
METHOD_VERSION = 1

UNKNOWN = "unknown"
KINDS = ("task", "right", "norm", "competence", "process", "documentation", "organisation", "plan", "supervision", "appeal")
CHAIN_LEVELS = ("input", "activity", "service")
# The level of each kind. A task and a right have none of their own: see ``_level``.
_LEVEL_OF = {"norm": "input", "competence": "input", "process": "activity", "documentation": "activity", "organisation": "activity",
             "plan": "activity", "supervision": "activity", "appeal": "activity"}


def _re(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


def _set(words: str) -> frozenset[str]:
    return frozenset(words.split())


# A full stop ends a sentence only before a capital letter: "innen 15. februar" goes on.
_WORD = re.compile(r"[\wæøåÆØÅ-]+|[;:]|\.(?=\s*(?:$|[A-ZÆØÅ]))")

# --- the marked words are not a duty --------------------------------------------------------------------------------
# "for at kommunen skal kunne", "dersom kommunen skal", "barnehager i kommunen skal", "andre enn kommuner skal"
_NOT_THE_SUBJECT = _re(r"\b(?:at|om|dersom|hvis|når|som|enn|før|i|for|av|fra|frå|med|til|hos|ved|på|mellom|mot)\s+(?:den\s+|alle\s+)?$")
# what others do to the kommune, and the court it belongs to
_DONE_TO = _re(r"^\W*(?:(?:også|selv|sjølv)\s+)?(?:sokne|få|varsles|varslast|gis|gjevast|høres|høyrast|orienteres|underrettes|informeres|kunne\s+få)\b")

# --- the verb of the duty -------------------------------------------------------------------------------------------
# The first of these infinitives after the marked words is the verb of the duty.
_SEE_TO = _set("sørge sørgje syte syta sikre påse")
_GIVE = _set("tilby tilbyde yte dekke dekkje dekkja betale betala utbetale skaffe finansiere erstatte refundere bistå hjelpe hjelpa veilede rettleie bygge byggje vedlikeholde")
_WORK_FOR = _set("fremme arbeide bidra medvirke tilrettelegge stimulere motivere støtte ivareta drive iverksette forebygge motta besørge utføre")
_HANDLE = _set("vurdere behandle avgjøre avgjere fatte treffe innvilge avslå avvise godkjenne varsle underrette informere orientere kunngjøre kunngjere offentliggjøre "
               "sende oversende videresende innhente undersøke undersøkje fastsette fastsetje fastsetta foreta sette setje høre høyre uttale anbefale foreslå bestemme beregne berekne "
               "forelegge prioritere likebehandle avklare endre inndra oppmode anmode be utferde utstede melde opplyse opplysa legge leggje ta vedta bruke anvende gjøre gjere "
               "redegjøre evaluere kartlegge identifisere utrede krevje kreve delta samtykke tildele annullere oppheve rette begrunne grunngi søke indeksregulere avsette disponere "
               "fremlegge framlegge vedlegge innkalle overføre fullføre nedlegge stille avgrense avholde forestå synliggjøre forvalte "
               "stadfeste konsultere involvere drøfte sluttbehandle tilbakebetale omregne forfølge følge følgje klargjøre bekrefte avgi")
_RECORD = _set("dokumentere registrere rapportere matrikkelføre journalføre protokollere arkivere kartfeste godtgjere godtgjøre innrapportere")
_ORGANISE = _set("samarbeide samordne inngå organisere etablere opprette oppnevne oppnemne velge velje utpeke ansette tilsette bemanne delegere koordinere")
_OTHER = _set("gi gje gjeva ha føre utarbeide lage gjennomføre planlegge planleggje kontrollere oppfylle være vere holde halde se sjå ferdigstille")
_VERBS = _SEE_TO | _GIVE | _WORK_FOR | _HANDLE | _RECORD | _ORGANISE | _OTHER
_PRESENT = {"sørger": "sørge", "sørgjer": "sørge", "syter": "syte", "dekker": "dekke", "dekkjer": "dekke", "betaler": "betale", "betalar": "betale", "bærer": "dekke", "ber": "dekke",
            "finansierer": "finansiere", "tilbyr": "tilby", "skaffer": "skaffe", "organiserer": "organisere", "gjennomfører": "gjennomføre", "rapporterer": "rapportere",
            "fører": "føre", "gir": "gi", "gjev": "gi"}

# --- what it is done to ---------------------------------------------------------------------------------------------
_APPEAL = _re(r"\bklag(?:a|e|en|er|ene|ar|ane|esak\w*|einstans\w*|enemnd\w*|ebehandling\w*)\b")
_SUPERVISION = _re(r"\b(?:\w*tilsyn|inspeksjon\w*|kontroll|kontrollen|kontroller|resultatkontroll)\b")
_PLAN = _re(r"\b(?:\w*plan(?:en|ar|er|ane|ene)?|\w*planstrategi\w*|\w*strategi(?:en|er|ar)?|handlingsprogram\w*|\w*budsjett\w*)\b")
_WRITTEN = _re(r"\b(?:\w*rapport(?:en|er|ar)?|rapportering|\w*re[gk]nskap\w*|\w*rekneskap\w*|\w*register|registre|registeret|journal\w*|protokoll\w*|møtebok|referat\w*|\w*oversi[kg]t\w*|oversyn|statistikk\w*|"
               r"dokumentasjon\w*|årsberetning\w*|årsmelding\w*|arkiv\w*|liste\w*|matrikkelen)\b")
_RECORDED = _re(r"\b(?:registrer\w*|rapporter\w*|dokumenter\w*|journalfør\w*|protokollfør\w*|arkiver\w*)\b")
_ORGAN = _re(r"\b(?:\w*(?:enhet|eining|utvalg|utval|nemnd|råd|koordinator|kontakt|vesen|organ|styre|korps|leder|leiar|sjef|lege|ombud|sekretariat|vakt|avdeling|samarbeid|samordning|avtale|avtaler|avtalar))\b")
_STAFF = r"(?:tilsett\w*|tilsatt\w*|ansatt\w*|tilsetjast|ansettes|personell\w*|personal\w*|lærar\w*|lærer\w*|rektor\w*|medarbeid\w*|bemanning\w*|dei som skal undervise|(?:som|de som) (?:skal )?(?:utfører|utøve|utøver|undervis\w+))"
_COMPETENCE = _re(rf"\b(?:(?<!behovet for )(?<!behov for )kompetanse(?:n)?\b(?! lokalt)|politiattest\w*|{_STAFF}.{{0,140}}\b(?:kompetanse\w*|utdanning\w*|ferdighet\w*|ferdigheiter|kunnskap\w*|opplæring|"
                  rf"krava?|kravene|utvikle seg|kjenner til|merksame|oppmerksomme|kvalifi\w+)|opplæring av (?:\w+\s+){{0,2}}(?:personell\w*|ansatte|tilsette))")
_NORM = _re(r"\b(?:bemanning\w*|tilstrekkelig antall|tilstrekkeleg tal|minimum \d+|maksimalt \d+|\d+(?:,\d+)? (?:prosent|kroner|timer|timar)|\d+ %|"
            r"minst (?:én|ein|ett|to|tre|fire|\d+) (?!gang|uke|veke|måned|dag|år)\w+)")
_ONES_RIGHT = _re(r"\b(?:har|med|sin|deira|deires|samme) (?:rett|krav) (?:til|på)\b|\brett(?:en|ar|er|ane|ene)?\b.{0,40}\btil\b|\bhar krav på\b|\b\w+ets? rett\b")
_TELL = _re(r"\b(?:opplysning\w*|opplysingar|informasjon\w*|melding\w*|beskjed|svar|uttal\w*|underretning|varsel|bestemmelser|føresegner|begrunnelse|grunngiving|samtykke|tillatelse|løyve|høve|anledning|"
            r"mulighet\w*|tilbakemelding|fråsegn\w*|innsyn|vedtak|frist\w*|pålegg|forskrift)\b")
_ADVICE = _re(r"\b(?:råd|veiledning|rettleiing|hjelp|bistand|støtte)\b")
_SERVICE = _re(r"\b\w*(?:(?<!for)tjenest|tenest|tilbud|tilbod|opplæring|undervisning|hjelp|omsorg|behandling|bolig|bustad|plass|skyss|transport|tilskudd|tilskot|støtte|stønad|vann|vatn|avløp|avfall|renovasjon|"
               r"barnehage|skole|skule|tolk|veiledning|rettleiing|bistand|krisesenter|bibliotek|utgift|kostnad|tilfluktsrom|introduksjonsprogram|reisefølgje|losji|følgje)\w*")
_ARRANGE = _re(r"^\s*til rette\b")


def _verb(token: str) -> str | None:
    word = token.lower()
    return word if word in _VERBS else None


def _first_words(text: str, number: int) -> str:
    """The first words of a text, not past a full stop, semicolon or colon."""
    end = 0
    for count, match in enumerate(_WORD.finditer(text)):
        if count >= number or match.group(0) in ".;:":
            break
        end = match.end()
    return text[:end]


def _verb_and_rest(before: str, words: str, after: str, form: str) -> tuple[str | None, str]:
    """The verb of the duty and what follows it. For a passive the subject stands before: "Klage skal avgjøres av kommunen"."""
    if form == "passive":
        done = [w for w in re.findall(r"[\wæøåÆØÅ-]+(?:es|as|ast)(?=\s+av\b)", words, re.IGNORECASE)]
        stem = re.sub(r"(?:es|as|ast)$", "e", done[-1].lower()) if done else ""
        return (stem if stem in _VERBS else None), re.split(r"[.;:]\s", before)[-1] + " " + words
    if form == "present":
        said = words.lower().split()
        verb = next((_PRESENT[w] for w in said if w in _PRESENT), None)
        return verb, " ".join(said[said.index(next(w for w in said if w in _PRESENT)) + 1:]) + after if verb else after
    if re.search(r"\b(?:ansvar|ansvaret)$|\bsørgj?e$", words, re.IGNORECASE):
        return _inner("sørge", after)
    verb, rest = _first_verb(after)
    return _inner(verb, rest) if verb in _SEE_TO else (verb, rest)


def _first_verb(text: str) -> tuple[str | None, str]:
    for match in _WORD.finditer(text):
        if match.group(0) in ".;":
            break
        if (verb := _verb(match.group(0))) and not text[: match.start()].lower().endswith("etter å "):
            return verb, text[match.end():]
    return None, ""


def _inner(verb: str, rest: str) -> tuple[str, str]:
    """"Sørge for å rapportere" and "har ansvar for å føre tilsyn": the verb after "å" says what the duty is."""
    if opening := re.match(r"\s*(?:for\s+)?å\s+", rest):
        inner, after = _first_verb(rest[opening.end():])
        if inner:
            return inner, after
    return verb, rest


def _kind(verb: str, rest: str) -> str:
    near, wide = _first_words(rest, 5), _first_words(rest, 14)
    far = _first_words(rest, 40)
    if _APPEAL.search(_first_words(rest, 3)) and verb not in _GIVE:
        return "appeal"
    if verb in _SEE_TO or verb in ("ha", "krevje", "kreve", "innhente", "gi") and not (verb == "gi" and _TELL.search(near)):
        if _COMPETENCE.search(far if verb in _SEE_TO else near):
            return "competence"
    if verb == "oppfylle" or verb in _SEE_TO | _GIVE | {"gi", "gje", "ta", "ivareta"}:
        if _ONES_RIGHT.search(wide):
            return "right"
    if verb in ("kontrollere", "forfølge") or verb in _SEE_TO | {"føre", "utføre", "gjennomføre", "foreta", "organisere", "drive"} and _SUPERVISION.search(near):
        return "process" if re.search(r"\bsøknad\w*|\bopplysning\w*|\bmatrikkel\w*", near, re.IGNORECASE) else "supervision"
    if verb == "fremme" and re.search(r"\bforslag", near, re.IGNORECASE):
        return "process"
    if verb in ("planlegge", "planleggje") and not rest.startswith(","):
        return "plan"
    if verb in _SEE_TO | {"utarbeide", "lage", "ha", "vedta", "ferdigstille", "fastsette", "fastsetje", "endre", "etablere"} and _PLAN.search(wide if verb in _SEE_TO else near):
        if verb not in _SEE_TO or re.search(r"utarbeid|lag[ea]|vedt|plan(?:en|ar|er)?\b", near + wide, re.IGNORECASE) and re.search(r"utarbeid|vedt|lages|lagast|laga|^\s*for (?:\w+ )?\w*plan", wide, re.IGNORECASE):
            return "plan"
    if verb in _RECORD:
        return "documentation"
    if verb in {"føre", "ha", "utarbeide", "lage", "sende", "levere", "avgi", "holde"} and _WRITTEN.search(near) or verb in ("holde", "halde") and re.search(r"\bregnskap|\brekneskap", wide, re.IGNORECASE) or verb == "føre" and re.search(r"\b(?:inn|opplysning\w*|opplysningar)\b", near, re.IGNORECASE):
        return "documentation"
    if verb in _SEE_TO and _RECORDED.search(wide):
        return "documentation"
    if verb not in _HANDLE and verb not in _RECORD and _NORM.search(wide):
        return "norm"
    if verb in _ORGANISE or verb in _SEE_TO | {"ha"} and _ORGAN.search(near):
        return "organisation"
    if verb in ("gi", "gje", "gjeva"):
        return "task" if _ADVICE.search(near) or not _TELL.search(wide) else "process"
    if verb in ("legge", "leggje"):
        return "task" if _ARRANGE.match(rest) else "process"
    if verb in ("ta", "følge", "følgje", "se", "sjå"):
        return "task" if re.match(r"\s*(?:i?mot|inn|opp|til at)\b", rest, re.IGNORECASE) else "process" if verb in _HANDLE else UNKNOWN
    if verb in ("gjennomføre", "utføre"):
        return "task" if re.search(r"\btiltak|\bopplæring|\bprogram|\btenest|\btjenest|\boppgav", near, re.IGNORECASE) else "process"
    if verb == "ha":
        if re.search(r"\binternkontroll", near, re.IGNORECASE):
            return "process"
        return "task" if re.search(r"\b(?:\w*tilbud|\w*tilbod|\w*beredskap|\w*(?<!for)tjeneste\w*|\w*teneste\w*)\b", near, re.IGNORECASE) else UNKNOWN
    if verb in ("utarbeide", "lage", "ferdigstille") or verb in _HANDLE:
        return "process"
    if verb in _SEE_TO | _GIVE | _WORK_FOR:
        return "task"
    return UNKNOWN


def _level(kind: str, verb: str, rest: str) -> str:
    if kind in ("task", "right"):
        return "service" if verb in _GIVE or verb in ("gi", "gje", "gjeva") or _SERVICE.search(_first_words(rest, 12)) else UNKNOWN
    return _LEVEL_OF.get(kind, UNKNOWN)


def kind_and_level(sentence: str, words: str, form: str = "kommune", occurrence: int = 0) -> tuple[str, str]:
    """The kind and the level of the duty in one sentence. ``occurrence`` tells the marked words from the same words earlier in it."""
    start = -1
    for _ in range(occurrence + 1):
        start = sentence.find(words, start + 1)
    if start < 0:
        return UNKNOWN, UNKNOWN
    before, after = sentence[:start], sentence[start + len(words):]
    subject_first = not re.match(r"(?:skal|må|pliktar|plikter)\b", words, re.IGNORECASE)
    if form != "present" and _DONE_TO.match(after) or subject_first and form in ("kommune", "body", "shared") and _NOT_THE_SUBJECT.search(before):
        return UNKNOWN, UNKNOWN
    verb, rest = _verb_and_rest(before, words, after, form)
    if verb is None:
        return UNKNOWN, UNKNOWN
    kind = _kind(verb, rest)
    return kind, _level(kind, verb, rest)


def with_kinds(statements: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The marked sentences of one section, each with ``kind`` and ``chain_level``, in the order they were given."""
    seen: Counter[tuple[Any, str, str]] = Counter()
    out = []
    for statement in statements:
        key = (statement.get("paragraph"), statement["sentence"], statement["words"])
        kind, level = kind_and_level(statement["sentence"], statement["words"], statement.get("form") or "kommune", seen[key])
        seen[key] += 1
        out.append({**statement, "kind": kind, "chain_level": level})
    return out


def of_section(values: Iterable[str], known: tuple[str, ...]) -> list[str]:
    """What a section is said to be: every known kind (or level) among its sentences, in the order of the list, or ``unknown`` alone."""
    found = set(values)
    return [value for value in known if value in found] or [UNKNOWN]
