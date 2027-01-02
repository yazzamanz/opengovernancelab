"""The gate in front of every text a model wrote: its citations, its quotes, and the premise of the question (issue #256).

A language model cites sections that do not exist and explains why a rule was repealed that never was (failure modes
F-10 and F-11). So a stored draft reaches a build only through this module. No model is called here or on the portal:
the gate reads a draft that was written earlier, and checks it against the documents and sections of the build.

**What a draft must keep to**, or it is left out whole:

1. It is made of claims and nothing else, and every claim cites at least one section.
2. Every citation lands on one section of the build, in a document that is not ``not_in_force`` on the day the draft
   was written or on the day of the pack, and the section is not marked repealed.
3. Every quote, given beside a citation or in quotation marks inside a claim, stands word for word in a cited section.
4. A section or a law named in the words of a claim is one the claim cites. A source the build does not hold (a court
   decision, a proposition, a web address) cannot be checked, so a claim that names one is refused.
5. A ledd that a citation or a claim names ("§ 8 tredje ledd") is one the section has.
6. Where a citation gives the version of the text the model read (``text_version``), the section still has that text. A draft
   that tells what one section says today is left out when the section is changed, until it is written again.
7. When the question rests on something the build contradicts, the draft corrects it or declines. The correction the
   reader sees first is written by this module from the build, never by the model.
8. Where words beside a name say which act is meant ("den nye forvaltningsloven", "forvaltningsloven 2025"), the name gives
   that act only. When the build cannot tell which act the words mean, nothing is guessed: a question is corrected or
   declined, and a claim or a citation is refused (issue #325).

**What the gate cannot see.** It reads names, numbers, quotes and a few words for repeal. It does not know whether a
claim follows from the section it cites. It counts the ledd of a section and does not read what they say, so a claim may
name the wrong one of them. It does not look up a letter or a number under a ledd ("bokstav b"), or a ledd inside a
numbered part of a section ("§ 6 nr. 4 sjette ledd"). It does not find a
false premise about what a section says ("why does § 1 demand two adults per child?"). Text that passes is still
unreviewed, and says so.

Anything the gate cannot read is refused, not let through.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from ogl_ontology.ids.citation import citation_names, match_names, name_key, other_spellings, read_places, section_numbers
from ogl_ontology.ids.legal import law_graph_id, parse_document_ref, section_at, section_number
from ogl_ontology.services.compliance import fingerprint

from .inforce import read as read_in_force

MARKS = {"answer": "Svar fra KI", "proposal": "Forslag fra KI", "summary": "Oppsummert av KI", "description": "Skrevet av KI",
         "reasoning": "Begrunnelse skrevet av KI"}
OUTCOMES = ("answered", "premise_corrected", "declined")
REVIEW_STATUS = "unreviewed"
DRAFT_FIELDS = {"id", "kind", "question", "written_on", "generated_by", "review_status", "outcome", "claims", "edited_on"}
CLAIM_FIELDS = {"text", "citations"}
CITATION_FIELDS = {"citation", "section_id", "quote", "text_version"}
# The states Lovdata's field leaves open: the text may be cited, and the row says that the data does not settle it.
OPEN_STATES = {
    "in_force_in_part": "Bare deler av loven eller forskriften er i kraft, og dataene sier ikke hvilke. Den siterte paragrafen kan høre til delen som ikke er i kraft ennå.",
    "in_force_open": "Dataene sier ikke om alle deler av loven eller forskriften er satt i kraft.",
    "not_read": "Dataene sier ikke når loven eller forskriften trådte i kraft.",
}

LONGEST_NAME = 16  # words; the longest names a citation gives a law by are shorter
_WORD = re.compile(r"\S+")
_EDGE = "«»“”„\"'()[],;:!?"
_LAW_WORD = re.compile(r"\b[\w-]*(?:loven|lova|forskriften|forskrifta|traktaten|konvensjonen)s?\b", re.IGNORECASE)
# Words that point at a law already named, or at laws in general; they are no name.
_NO_NAME = re.compile(r"(?:(?:endrings|hoved|sær|tilleggs|ramme|fullmakts)?(?:loven|lova)|(?:endrings)?(?:forskriften|forskrifta)|konvensjonen|traktaten)s?", re.IGNORECASE)
_ID = re.compile(r"\b(?:LOV|FOR)-\d{4}-\d{2}-\d{2}(?:-\d+)?(?![\d-])", re.IGNORECASE)
_DATED = re.compile(r"\b(?:lov|forskrift)\s+(?:av\s+)?\d{1,2}\.?\s+[a-zæøå]+\s+\d{4}(?:\s+nr\.?\s*\d+)?", re.IGNORECASE)
# What stands before the last part of a name written "kvalitet- og internkontrollforskriften": the last part alone is another name (issue #1029).
_CUT_NAME = re.compile(r"(?<![\w-])(?:[\w-]*\w-\s*,\s*)*[\w-]*\w-\s*(?:(?:og/eller|og|eller|samt)\s+|/\s*)$", re.IGNORECASE)
_CUT_PART = re.compile(r"([\w-]*\w)-(?=[\s,/])")
_NAME_ENDS = re.compile(r"(loven|lova|forskriften|forskrifta)s?\W*$", re.IGNORECASE)
_CUT_REACH = 120  # characters; how far before a name the parts of it are looked for
_SIGN = re.compile(r"§§?")
_LIST_GOES_ON = re.compile(r"\s*(?:,|og\b|til\b|[–—-])\s*(?:§\s*)?(?:\d|[.?!]?\s*$)", re.IGNORECASE)  # a list with a part that was not read
# The same with words between that name a part of the section before them, which the reader stops at: "§§ 1, 2 nr. 3 og 99",
# "§§ 1, 2 siste ledd og 99" (issue #326). A number that is an ordinal ("nr. 3, 2. punktum") is no section.
_ORDINAL = r"(?:(?:nest\s+)?siste|første|fyrste|andre|annet|annen|anna|tredje|fjerde|femte|sjette|sjuende|syvende|åttende|niende|tiende|\d+\.)"
_PART = (rf"(?:{_ORDINAL}(?:(?:\s*,\s*|\s+(?:og|til|eller)\s+){_ORDINAL})*\s+(?:ledd(?:et)?|punktum|setning(?:en)?|strekpunkt|punkt|alternativ|del)(?!\w)"
         r"|(?:nr|nummer|pkt|punkt(?:et)?|bokstav(?:en|ene|ane)?|litra|alternativ|strekpunkt|ledd)(?!\w)\.?\s*(?:\d+(?:\.\d+)*(?!\w)|[a-zæøå](?!\w))\)?|\([^()]*\))")
_NEXT_NUMBER = r"\s*(?:,\s*)?(?:(?:og|samt|eller|til|jfr?\.?)(?!\w)|(?<=\s)[–—-](?=\s)|[–—]|(?<=,))\s*\d+(?!\d)(?!\.(?-i:\s*[a-zæøå]))"
_LIST_GOES_ON_AFTER_PARTS = re.compile(rf"(?:\s*(?:(?:,|(?:og|samt|eller|til)(?!\w)|[–—-])\s*)?{_PART})++{_NEXT_NUMBER}", re.IGNORECASE)
_NUMBER_LATER = re.compile(_NEXT_NUMBER, re.IGNORECASE)  # asked of a citation alone, where every word is part of it
# A ledd named by its number, where read_places does not reach: before the §, after other words, or as a word it does not know.
_LEDD_NUMBERS = {**{word: n for n, words in enumerate((
    "første fyrste", "andre annet annen anna", "tredje", "fjerde", "femte", "sjette", "sjuende syvende sjuande", "åttende åttande", "niende niande", "tiende tiande",
    "ellevte", "tolvte", "trettende trettande", "fjortende fjortande", "femtende femtande", "sekstende sekstande", "syttende syttande", "attende attande",
    "nittende nittande", "tjuende tjuande"), start=1) for word in words.split()}}
_LEDD = re.compile(rf"(?<!\w)(?:(?P<word>{'|'.join(_LEDD_NUMBERS)})|(?P<figure>\d+)\.)\s+ledd(?:et)?(?!\w)|(?<!\w)ledd\s+(?P<after>\d+)(?!\w|\.\s*\w)", re.IGNORECASE)
# A ledd inside a numbered part of a section: "§ 6 nr. 4 første og sjette ledd", "§ 6 (4) andre ledd", "sjette ledd i nr. 4".
_PART_NUMBER = r"(?:(?<!\w)(?:nr|nummer|pkt|punkt)\.?\s*\d+(?:\.\d+)*(?:\s?[a-zæøå](?!\w))?|\(\d+\))"
_IN_PART_BEFORE = re.compile(rf"{_PART_NUMBER}[\s,]*(?:(?:{'|'.join(_LEDD_NUMBERS)}|\d+\.|ledd(?:et)?|og|eller|til)(?!\w)[\s,]*)*$", re.IGNORECASE)
_IN_PART_AFTER = re.compile(rf"\s*(?:i|av|under|til)\s+{_PART_NUMBER}", re.IGNORECASE)
_AFTER = re.compile(r"\s+(?:i|av)\s+(?=\S)", re.IGNORECASE)
# Words that may stand right before a § without being a name.
_BEFORE_SIGN = {"", "og", "eller", "samt", "til", "i", "av", "etter", "jf", "jf.", "jfr", "jfr.", "se", "ved", "med", "fra", "under", "at", "som", "enn", "hvis", "når",
                "sier", "seier", "er", "var", "ble", "blei", "gjelder", "gjeld", "krever", "krev", "gir", "gjev", "ifølge", "ifølgje", "følger", "følge", "følgje", "både",
                "også", "hva", "kva", "hvorfor", "kvifor", "lovens", "loven", "lova", "lovas", "forskriftens", "forskriften", "forskrifta", "denne", "paragraf", "paragrafen",
                "bestemmelsen", "føresegna", "da", "men", "skal", "kan", "må"}
_QUOTED = re.compile(r"«([^«»]*)»|“([^“”]*)”|„([^„“”]*)[“”]|\"([^\"]*)\"|(?<!\w)['‘’‚`´](.+?)['‘’`´](?!\w)", re.DOTALL)
# A single mark after a letter is an apostrophe ("Lars' plass"); anywhere else it opens a quote.
_QUOTE_SIGNS = re.compile(r"[«»“”„‟‹›\"″]|(?<!\w)['‘’‚‛`´]")
_OUTSIDE = re.compile(
    r"https?://|www\.|\bHR-\d{4}|\bRt\.?[\s-]*(?:\d{4}|s\.)|\bRG[\s-]+\d{4}|\bL[ABEFGHR]-\d{4}|\bT[A-ZÆØÅ]{3}-\d{4}|\bPTL?-\d{4}|\bSOM-?\d{4}|\bNOU\b|\b(?:Ot|St)\.?\s?(?:prp|meld)"
    r"|\bProp\.|\bInnst\.|\bMeld\.\s?St|\bRundskriv\w*|\bHøyesterett\w*|\bHøgsterett\w*|\blagmannsrett\w*|\btingrett(?:en|ens)?\b|\bSivilombud\w*|\bEMD\b|\bEU-domstol\w*",
    re.IGNORECASE)

# A sentence that says a law or section is gone. A mention is written \ue000<number>\ue001 when these are read.
_M = "\ue000(\\d+)\ue001"
_GAP = r"(?:\s+(?!ikke\b|ikkje\b|aldri\b|etter\b|jf\b)[^\s.?!;]+)"
_GONE = r"(?:opphevet|oppheva|opphevd|avskaffet|avskaffa|avviklet|avvikla|fjernet|fjerna|slettet|sletta|erstattet|erstatta)\b"
_AUX = r"\b(?:ble|blei|vart|blir|er|var|har|hadde|skal|vil|være|vere|blitt)"
_NOT_LONGER = r"(?:(?:gjelder|gjeld|gjaldt)\s+ikk(?:e|je)\s+lenge[r]?|ikk(?:e|je)\s+lenge[r]?\s+(?:gjelder|gjeld|gjeldende|gjeldande|i\s+kraft)|slutt(?:et|a)\s+å\s+gjelde|gjekk\s+ut|(?:gikk|trådte|er|gjekk)\s+ut\s+av\s+kraft|(?:falt|fall)\s+bort|(?:har|hadde)\s+ikk(?:e|je)\s+lenge[r]?\s+(?:virkning|verknad)|(?:er|ble|blei|vart)\s+ikk(?:e|je)\s+(?:videreført|vidareført)|ikk(?:e|je)\s+(?:lenge[r]?\s+i\s+bruk|i\s+bruk\s+lenge[r]?))"
_UNLESS_BASIS = r"(?<!etter )(?<!jf\. )(?<!hjemmel i )(?<!heimel i )(?<!medhold av )(?<!medhald av )"


_LAWMAKER = r"(?:Stortinget|Kongen|regjeringen|regjeringa|departementet|de|dei|man|ein|vi)"


def _repeal_patterns(subject: str) -> list[re.Pattern[str]]:
    return [re.compile(p, re.IGNORECASE) for p in (
        rf"{_AUX}{_GAP}{{0,3}}\s+{_UNLESS_BASIS}{subject}{_GAP}{{0,4}}\s+{_GONE}",                     # ble M opphevet
        rf"{_UNLESS_BASIS}{subject}{_GAP}{{0,3}}\s+{_AUX[2:]}{_GAP}{{0,3}}\s+{_GONE}",                 # M ble opphevet
        rf"{_UNLESS_BASIS}{subject}{_GAP}{{0,3}}\s+(?:oppheves|avskaffes|oppheva\s+vert)\b",            # M oppheves
        rf"\b(?:opphevelsen|opphevinga|opphevingen|avskaffelsen|avskaffinga|avviklingen)\s+av{_GAP}{{0,3}}\s+{subject}",
        rf"{_UNLESS_BASIS}{subject}{_GAP}{{0,3}}\s+{_NOT_LONGER}",                                       # M gjelder ikke lenger
        rf"\b(?:gjelder|gjeld|er)\s+ikk(?:e|je){_GAP}{{0,3}}\s+{subject}{_GAP}{{0,2}}\s+lenge[r]?\b",    # gjelder ikke M lenger
        rf"\b(?:falt|fall)\s+{subject}\s+bort\b",                                                      # hvorfor falt M bort
        rf"\b(?:erstattet|erstatta|avløste|avløyste)\s+{subject}",                                        # hva har erstattet M
        rf"\bslutt(?:et|a)\s+{subject}\s+å\s+gjelde\b",                                                # sluttet M å gjelde
        rf"\b{_LAWMAKER}\s+(?:har\s+|hadde\s+)?(?:opphevet|oppheva|opphevde|avskaffet|avskaffa)\s+{subject}",  # Stortinget opphevet M
        rf"\b(?:opphevet|oppheva|opphevde|avskaffet|avskaffa)\s+{_LAWMAKER}\s+{subject}",                  # opphevet Stortinget M
    )]


_REPEAL = _repeal_patterns(_M)
_GENERIC = r"\b(?:loven|lova|forskriften|forskrifta|paragrafen|bestemmelsen|føresegna|regelen|kravet|den|det)"
_REPEAL_IN_CLAIM = _REPEAL + _repeal_patterns(_GENERIC)
# The question itself says the law is not in force yet ("når trer X i kraft?"), so its premise is right. Words that say it
# is in force now ("siden X er i kraft", "i dag") take that back: they are the false premise, not the correction of it.
_NOT_YET = re.compile(r"\bikk(?:e|je)\s+(?:\w+\s+)?i\s+kraft|\b(?:når|dersom|hvis|vil|skal)\b[^.?!]*\b(?:trer|tre|settes|sett|satt)\b[^.?!]*\bi\s+kraft"
                      r"|\b(?:kommende|komande)\b", re.IGNORECASE)
_SAYS_NOW = re.compile(r"\bi\s+dag\b|\b(?:nå|no)\s+(?:gjelder|gjeld)|\bgjeld(?:ende|ande)\b|\b(?:er|var|ble|blei|vart|trådte|trådt|tredde|kom|har\s+vært)\s+(?:(?!ikk)\w+\s+){0,2}i\s+kraft",
                       re.IGNORECASE)


# Words beside a name that say which act of that name is meant: "den nye forvaltningsloven", "forvaltningsloven 2025",
# "forvaltningsloven av 1967", "forvaltningsloven (2025)" (issue #325). "i 2025" says when, not which, and is not read.
_AGE_BEFORE = re.compile(r"(?:(?<!\w)(?:den|det|de|dei)\s+)?(?<!\w)(?P<age>nye|gamle)\s+$", re.IGNORECASE)
_YEAR = r"1[6-9]\d\d|20\d\d"
_YEAR_AFTER = re.compile(rf"\s*(?:(?:av|fra|frå)\s+(?P<year>{_YEAR})|\((?P<bracketed>{_YEAR})\)|(?P<bare>{_YEAR}))(?![\w-])(?!\.\d)", re.IGNORECASE)


_IN_WORDS = re.compile(r"\bparagraf(?P<many>ene|ane|er|ar)?\s+(?=\d)", re.IGNORECASE)
_ARTICLE = re.compile(r"\b(?:artikkel|artiklene|artiklane|art\.)\s*(\d+)", re.IGNORECASE)
_CHAPTER = re.compile(r"\b(?:kapittel|kapitlene|kapitla|kap\.)\s*\d", re.IGNORECASE)


def _with_signs(text: str) -> str:
    """"paragraf 8" written "§ 8", so that both are read the same way."""
    return _IN_WORDS.sub(lambda m: "§§ " if m["many"] else "§ ", text)


def _compact(number: str | None) -> str:
    return re.sub(r"\s+", "", number or "").lower()


def _name_begins(text: str, start: int) -> int:
    """Where the name begins whose last part stands at ``start``: before "kvalitet- og ", or at ``start`` when nothing is cut."""
    cut = _CUT_NAME.search(text, max(0, start - _CUT_REACH), start)
    return cut.start() if cut else start


def _spaces(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def closed_up(text: str | None) -> str:
    """One space between words and none before a mark: what a quote and a section are compared as.

    A section's text had "§ 13-7 , har" where a link ended before the comma (issue #1530). Quotes written then are the same
    words as the text has now, and the other way round. Only for comparing: nothing shown is changed by it.
    """
    return re.sub(r" (?=[,.;:)])", "", " ".join((text or "").split()))


@dataclass(frozen=True)
class Mention:
    """A law, or a section of one, named in running text. ``documents`` is empty when no document of the build has the name."""

    start: int
    end: int                   # where the reading stopped, past a letter after a space ("§ 14 a")
    text: str
    documents: tuple[str, ...]
    law: str = ""              # the name as written, without the section
    numbers: tuple[str, ...] = ()
    named: bool = True         # False for a bare "§ 8" with no law beside it
    readable: bool = True      # False when what stands before or after the § cannot be read
    qualifier: str = ""        # words that say which act of the name is meant ("nye", "2025"); with no documents when they do not settle it


@dataclass
class Sources:
    """The documents and sections of one build, looked up by the names and numbers a citation gives."""

    documents: Mapping[str, Mapping[str, Any]]
    sections: Mapping[str, Mapping[str, Any]]
    names: dict[str, tuple[set[str], set[str]]] = field(default_factory=dict)  # by document, as citation_names gives them
    by_name: dict[str, set[str]] = field(default_factory=dict)
    by_number: dict[tuple[str, str], list[str]] = field(default_factory=dict)
    order: dict[str, list[str]] = field(default_factory=dict)

    @classmethod
    def of(cls, documents: Iterable[Mapping[str, Any]], sections: Iterable[Mapping[str, Any]]) -> Sources:
        made = cls({d["id"]: d for d in documents}, {s["id"]: s for s in sections})
        for key, d in made.documents.items():
            made.names[key] = citation_names(d["kind"], d["lov_id"], d["title"], d["short_title"])
            for name in set().union(*made.names[key]):
                made.by_name.setdefault(name, set()).add(key)
        for key, s in sorted(made.sections.items(), key=lambda item: (item[1]["document_id"], item[1]["ordinal"])):
            made.by_number.setdefault((s["document_id"], _compact(s["number"])), []).append(key)
            made.order.setdefault(s["document_id"], []).append(key)
        return made

    def named(self, name: str) -> tuple[str, ...]:
        """The documents a name gives, by ``citation.match_names``. The index only picks which documents to ask it about."""
        near = {d for asked in {name, name.removesuffix("s")} for spelling in (asked, *other_spellings(asked)) for d in self.by_name.get(spelling, ())}
        return tuple(sorted(match_names(name, [(d, self.names[d]) for d in near])))

    def state(self, document: str, day: str) -> str | None:
        """The in-force state on ``day``, or on the pack's own day when that one says the document is not in force."""
        row = self.documents[document]
        if row.get("in_force_state") in (None, "not_in_force"):
            return row.get("in_force_state")
        return read_in_force(row.get("date_in_force_raw"), day)["state"]

    def titles(self, documents: tuple[str, ...], with_id: bool = False) -> str:
        """The short titles without the abbreviation after the dash; with the id when a name is shared."""
        rows = [self.documents[d] for d in documents]
        names = [re.split(r"\s[–-]\s", r.get("short_title") or r["title"])[0] for r in rows]
        if len(rows) == 1 and not with_id:
            return names[0]
        return " og ".join(f"{n} ({'LOV' if r['kind'] == 'law' else 'FOR'}-{r['lov_id'].removesuffix('-0')})" for n, r in zip(names, rows, strict=True))

    # --- names and sections in running text --------------------------------------------------------------------

    def _ending_at(self, text: str, end: int) -> tuple[int, int, tuple[str, ...]] | None:
        """The longest name of a document that ends at ``end``: (start, end, documents).

        None when that name is only the last part of a longer one that is not known (``_whole``). The longer names are asked for
        first, so "plan- og bygningsloven" is found.
        """
        words = [m for m in _WORD.finditer(text, 0, end)][-LONGEST_NAME:]
        for word in words:
            piece = text[word.start():end]
            start = word.start() + len(piece) - len(piece.lstrip(_EDGE))
            if found := self.named(name_key(piece.strip(_EDGE + " "))):
                found = self._whole(text[_name_begins(text, start):start], text[start:end], found)
                return (start, end, found) if found else None
        return None

    def _whole(self, before: str, name: str, found: tuple[str, ...]) -> tuple[str, ...]:
        """Those of ``found`` that ``name`` means when it stands after ``before``, the cut words of "kvalitet- og internkontrollforskriften".

        The last part alone is the name of another regulation there, so it means none (issue #1029). It means what it says in two
        cases: the cut words are laws of their own ("aksje- og allmennaksjeloven" is aksjeloven and allmennaksjeloven), or the
        document's own title has them ("Lov om fritids- og småbåter (småbåtloven)").
        """
        if not before:
            return found
        kind = _NAME_ENDS.search(name)
        if kind and all(self.named(name_key(part + kind[1])) for part in _CUT_PART.findall(before)):
            return found
        words = _spaces(before).lower()
        return tuple(d for d in found if words in _spaces(self.documents[d]["title"]).lower())

    def cut_names(self, text: str) -> set[str]:
        """The names in ``text`` that are written "kvalitet- og internkontrollforskriften" and that no document of the build has."""
        if "-" not in text:
            return set()
        begins = ((m, _name_begins(text, m.start())) for m in _LAW_WORD.finditer(text))
        return {_spaces(text[start:m.end()]) for m, start in begins if start < m.start() and self._ending_at(text, m.end()) is None}

    def _starting_at(self, text: str, start: int) -> tuple[int, int, tuple[str, ...]] | None:
        words = [m for m in _WORD.finditer(text, start)][:LONGEST_NAME]
        for word in reversed(words):
            if found := self.named(name_key(text[start:word.end()].strip(_EDGE + " "))):
                return start, word.end(), found
        return None

    def _by_age(self, documents: tuple[str, ...], age: str) -> tuple[str, ...]:
        """Which of ``documents`` "nye" or "gamle" means: of two with different days, the later or the earlier one.

        "nye" before the only document of a name is that document; "gamle" may mean one the build does not hold, so it
        gives none. Of three or more, which one is meant is not known, and none is given.
        """
        days = sorted((self.documents[d]["lov_id"][:10], d) for d in documents)
        if len(days) == 1:
            return documents if age == "nye" else ()
        if len(days) != 2 or days[0][0] == days[1][0]:
            return ()
        return (days[1][1],) if age == "nye" else (days[0][1],)

    def _qualified(self, text: str, laws: list[tuple[int, int, tuple[str, ...]]]) -> dict[tuple[int, int], tuple[int, int, tuple[str, ...], str]]:
        """The names in ``laws`` with words beside them that say which act is meant (issue #325), by where the name stands:
        the name with those words, the documents they give, and the words. A year is the year of the act's own date."""
        out = {}
        for a, b, documents in laws:
            age = _AGE_BEFORE.search(text, 0, a) if documents else None
            year = _YEAR_AFTER.match(text, b) if documents else None
            if not age and not year:
                continue
            meant, words, start, end = documents, [], a, b
            if age:
                meant, start = self._by_age(meant, age["age"].lower()), age.start()
                words.append(age["age"].lower())
            if year:
                said = year["year"] or year["bracketed"] or year["bare"]
                meant, end = tuple(d for d in meant if self.documents[d]["lov_id"].startswith(said)), year.end()
                words.append(said)
            out[(a, b)] = (start, end, meant, " ".join(words))
        return out

    def mentions(self, text: str, qualifiers: bool = False) -> list[Mention]:
        """Every law and section named in ``text``, in order. A name nothing in the build has comes with no documents.

        With ``qualifiers``, words beside a name that say which act is meant are read, and the name gives that act only
        (``_qualified``). The gate asks so; a reader that ties a page's citations to sections does not.
        """
        laws: list[tuple[int, int, tuple[str, ...]]] = []
        for pattern in (_ID, _DATED):
            for m in pattern.finditer(text):
                parsed = parse_document_ref(m.group())
                key = law_graph_id(parsed["lov_id"], parsed["kind"]) if parsed and parsed["kind"] else None
                laws.append((m.start(), m.end(), (key,) if key in self.documents else ()))
        for m in _LAW_WORD.finditer(text):
            if any(a <= m.start() < b for a, b, _ in laws):
                continue
            found = self._ending_at(text, m.end())
            if found:
                laws.append(found)
            elif not _NO_NAME.fullmatch(m.group()):
                laws.append((_name_begins(text, m.start()), m.end(), ()))
        qualified = self._qualified(text, laws) if qualifiers else {}
        said = {(start, end): (words, text[a:b]) for (a, b), (start, end, _, words) in qualified.items()}  # the words, and the name without them
        laws = [qualified[(a, b)][:3] if (a, b) in qualified else (a, b, d) for a, b, d in laws]
        out: list[Mention] = []
        taken: set[tuple[int, int]] = set()
        reach = 0
        for sign in _SIGN.finditer(text):
            if sign.start() < reach:  # the second § of "§§ 8 og § 9" is read with the first
                continue
            stop = next((s.start() for s in _SIGN.finditer(text, sign.end())), len(text)) if sign.group() == "§" else len(text)
            piece = text[sign.start():stop]
            # Read in the whole text: a bracket opened before the § says whether the one after "§ 8 a)" closes it (issue #350).
            read = section_at(text, sign.start())
            number = (read or section_number(piece))[0]
            listed = read_places(text, sign.start(), ("section",)) if sign.group() == "§§" else None
            numbers = [_compact(number)] if number else []
            if number and listed:
                numbers += [n for n in section_numbers(listed["places"])[1:] if n not in numbers]
            end = sign.end() + (len(re.match(r"\s*[\w-]*", text[sign.end():]).group()))  # type: ignore[union-attr]
            if read:  # "§ 14 a og § 15": what stands after the letter is read, and not from the space before it (issue #681)
                end = max(end, read[1])
            if listed:
                end = max(end, listed["end"])
            whole = sign.group() == "§" or (len(numbers) > 1 and not _LIST_GOES_ON.match(text[end:])  # "§§ 2-1 til" names more than was read
                                                 and not _LIST_GOES_ON_AFTER_PARTS.match(text[end:]))
            before = text[:sign.start()].rstrip(" ,\u00a0(")
            law = next(((a, b, d) for a, b, d in laws if b == len(before)), None) or self._ending_at(text, len(before))
            if law is None and (after := _AFTER.match(text, end)):
                law = next(((a, b, d) for a, b, d in laws if a <= after.end() < b), None) or self._starting_at(text, after.end())
                last = re.search(r"\S*$", before).group().strip(_EDGE).lower()  # type: ignore[union-attr]
                readable = last in _BEFORE_SIGN or law is not None
            else:
                last = re.search(r"\S*$", before).group().strip(_EDGE).lower()  # type: ignore[union-attr]
                sentence_end = before[-1:] in ".:;–—" and not re.search(r"\wl\.$", before)  # "xyzl. § 7" is an abbreviation nobody knows
                joined = bool(out) and out[-1].end == len(before)  # "§ 100 a, § 130 a": the word before is the letter of a section
                readable = law is not None or last in _BEFORE_SIGN or sentence_end or joined or bool(re.fullmatch(r"\d+(?:-\d+)*\s?\w?", last))
            named = law is not None
            if law is None and out and readable:  # "barnehageloven § 8 og § 9": the law is the one named last
                law = (sign.start(), end, out[-1].documents) if out[-1].documents else None
            if named:
                taken.add((law[0], law[1]))
            start, reach = min(law[0], sign.start()) if named else sign.start(), max(end, law[1] if named else end)
            out.append(Mention(start, reach, _spaces(text[start:reach]).strip(_EDGE), law[2] if law else (),
                               _spaces(said[law[:2]][1] if law[:2] in said else text[law[0]:law[1]]).strip(_EDGE) if named else "", tuple(numbers), named,
                               readable and whole and bool(numbers), said[law[:2]][0] if named and law[:2] in said else ""))
        out += [Mention(a, b, _spaces(text[a:b]).strip(_EDGE), d, _spaces(said[(a, b)][1] if (a, b) in said else text[a:b]).strip(_EDGE),
                        qualifier=said[(a, b)][0] if (a, b) in said else "") for a, b, d in dict.fromkeys(laws) if (a, b) not in taken]
        return sorted(out, key=lambda m: (m.start, m.end))

    def at(self, document: str, number: str) -> list[str]:
        return self.by_number.get((document, _compact(number)), [])

    # --- one citation ----------------------------------------------------------------------------------------

    def resolve(self, citation: Mapping[str, Any]) -> tuple[list[str], str | None]:
        """The sections a citation of a draft lands on, or the reason it does not."""
        section, written = citation.get("section_id"), citation.get("citation")
        if section is not None and section not in self.sections:
            return [], "section_not_in_build"
        if written is None:
            return ([section], None) if section else ([], "citation_not_read")
        signed = _with_signs(written)
        found = [m for m in self.mentions(signed, qualifiers=True) if m.numbers]
        if len(found) != 1 or not found[0].named or not found[0].readable:
            return [], "citation_not_read"
        at = signed.find("§§")
        if at >= 0 and (listed := read_places(signed, at, ("section",))) and _NUMBER_LATER.search(" " + _spaces(signed[listed["end"]:])):
            return [], "citation_not_read"  # "§§ 1, 2 om opptak og 99": words the reader stops at, and a number after them
        mention = found[0]
        if not mention.documents and mention.qualifier:
            return [], "act_meant_not_known"
        if not mention.documents:
            return [], "document_not_in_build"
        if len(mention.documents) > 1:
            return [], "name_shared_by_documents"
        keys: list[str] = []
        for number in mention.numbers:
            at = self.at(mention.documents[0], number)
            if not at:
                return [], "section_not_in_build"
            if len(at) > 1 and section not in at:
                return [], "number_shared_by_sections"  # an annex may start again at § 1
            keys += [section] if section in at else at
        if section is not None and section not in keys:
            return [], "section_id_is_another_section"
        return list(dict.fromkeys(keys)), None


def premise_findings(question: str | None, sources: Sources, day: str) -> list[dict[str, str]]:
    """What the question takes for granted and the build contradicts, each with a sentence for the reader.

    The sentences say what the data holds. A law that is not in it is never called repealed (rule 5).
    """
    if not question:
        return []
    question = _with_signs(question)
    mentions = sources.mentions(question, qualifiers=True)
    gone = _said_gone(question, mentions, _REPEAL)
    knows = bool(_NOT_YET.search(question)) and not _SAYS_NOW.search(question)
    # "tredje ledd i § 1": a ledd with no § right before it belongs to the only section the question names, if there is one.
    numbers = [n for m in mentions for n in m.numbers]
    named_ledd = [(at, n or (numbers[0] if len(numbers) == 1 else None), ledd) for at, n, ledd in ledd_named(question)]
    out: list[dict[str, str]] = []

    def add(finding: str, mention: Mention, text: str) -> None:
        if not any(f["finding"] == finding and f["mention"] == mention.text for f in out):
            out.append({"finding": finding, "mention": mention.text, "text": text})

    for number, m in enumerate(mentions):
        if not m.documents and m.qualifier:
            shared = sources.named(name_key(m.law))
            add("act_meant_not_known", m, f"Dataene har {sources.titles(shared, with_id=True) if shared else 'ingen lov eller forskrift'} med navnet «{m.law}», "
                                          f"og kan ikke avgjøre hvilken lov eller forskrift «{m.qualifier}» viser til.")
            continue
        if not m.documents:
            if m.named:
                add("document_not_in_build", m, f"Dataene har ingen gjeldende lov eller sentral forskrift med navnet «{m.law}». "
                                                "Navnet kan være feil, eller det kan gjelde noe dataene ikke dekker.")
            elif not m.readable:
                add("law_not_read", m, f"Loven eller forskriften som {m.text} i spørsmålet hører til, er ikke funnet i dataene.")
            continue
        ahead = {d for d in m.documents if sources.state(d, day) == "not_in_force"}
        held = {n: [k for d in m.documents for k in sources.at(d, n)] for n in m.numbers}
        # A name two acts share ("forvaltningsloven") may give a number only the one not in force has.
        only_ahead = {n for n, keys in held.items() if keys and all(sources.sections[k]["document_id"] in ahead for k in keys)}
        if (only_ahead or ahead == set(m.documents)) and not knows:
            passed = tuple(d for d in m.documents if d in ahead)
            verb = "er vedtatt, men er ikke i kraft ifølge dataene."
            if ahead == set(m.documents):
                add("not_in_force", m, f"{sources.titles(passed, with_id=bool(m.qualifier))} {verb}")
            else:
                add("not_in_force", m, f"Bare {sources.titles(passed, with_id=True)} har § {', § '.join(sorted(only_ahead))}. Den {verb}")
        for n, keys in held.items():
            if not keys:
                add("section_not_in_build", m, f"Dataene har ingen § {n} i {sources.titles(m.documents)}.")
            elif all(sources.sections[k]["status"] == "repealed" for k in keys) and number not in gone:
                add("section_repealed", m, f"§ {n} i {sources.titles(m.documents)} står som opphevet i Lovdatas data.")
        for at, n, ledd in named_ledd:
            # Only a section whose ledd the pack marks can be said not to have one.
            has = [sources.sections[k]["ledd"] for k in held.get(n or "", []) if sources.sections[k]["status"] != "repealed"]
            if (m.start <= at < m.end or len(numbers) == 1) and has and min(has) > 0 and ledd > max(has):
                add("ledd_not_in_section", m, f"§ {n} i {sources.titles(m.documents)} har {max(has)} ledd i Lovdatas data, og ikke noe ledd nummer {ledd}.")
        current = tuple(d for d in m.documents if d not in ahead)
        if number in gone and current:
            shared = len(m.documents) > 1 or bool(m.qualifier)  # a name the words narrowed to one act is shared too
            standing = [n for n in held if any(sources.sections[k]["status"] != "repealed" for d in current for k in sources.at(d, n))]
            if standing:
                signs = "§" if len(standing) == 1 else "§§"
                add("said_repealed_but_stands", m, f"{signs} {', '.join(standing)} i {sources.titles(current, with_id=shared)} står ikke som opphevet i dataene.")
            elif not m.numbers:
                also = f" {sources.titles(tuple(sorted(ahead)), with_id=True)} er vedtatt, men er ikke i kraft." if ahead else ""
                add("said_repealed_but_stands", m, f"{sources.titles(current, with_id=shared)} står i Lovdatas samling av gjeldende regelverk, og ikke som opphevet.{also}")
    return out


def ledd_named(text: str) -> list[tuple[int, str | None, int]]:
    """Every ledd named in ``text``: where, the section number it stands right after (None when it does not), and which ledd.

    Of "første til tredje ledd" the last is given: when a section has that one it has the others. A ledd inside a numbered
    part ("§ 6 nr. 4 sjette ledd") is left out: the build has the number of ledd in a section, not in a part of it.
    """
    out: list[tuple[int, str | None, int]] = []
    reach = 0
    spans = []
    for sign in _SIGN.finditer(text):
        if sign.start() >= reach and (read := read_places(text, sign.start(), ("section",))):
            in_part = bool(_IN_PART_AFTER.match(text, read["end"]))  # "§ 6 sjette ledd i nr. 4": said of the last place read
            out += [(sign.start(), _compact(p["section"]), max(p["ledd"])) for i, p in enumerate(read["places"], start=1)
                    if p.get("ledd") and not (in_part and i == len(read["places"]))]
            reach = read["end"]
            spans.append((sign.start(), reach))
    for m in _LEDD.finditer(text):
        if not any(a <= m.start() < b for a, b in spans) and not _IN_PART_BEFORE.search(text, 0, m.start()) and not _IN_PART_AFTER.match(text, m.end()):
            out.append((m.start(), None, _LEDD_NUMBERS[m["word"].lower()] if m["word"] else int(m["figure"] or m["after"])))
    return out


def _lacks_ledd(text: str, sections: Iterable[Mapping[str, Any]]) -> bool:
    """True when ``text`` names a ledd none of ``sections`` has: of those with its number, or of all when it gives none."""
    own = list(sections)
    for _, number, ledd in ledd_named(text):
        meant = [s for s in own if _compact(s["number"]) == number] or own
        if meant and not any(1 <= ledd <= s["ledd"] for s in meant):
            return True
    return False


def _said_gone(text: str, mentions: list[Mention], patterns: list[re.Pattern[str]]) -> set[int]:
    """The numbers of the mentions the text says are repealed; -1 when it says so of "the law" or "the section"."""
    masked, at = [], 0
    for number, m in enumerate(mentions):
        if m.start < at:
            continue
        masked += [text[at:m.start], f"\ue000{number}\ue001"]
        at = m.end
    whole = "".join([*masked, text[at:]])
    return {int(m.group(1)) if m.re.groups else -1 for p in patterns for m in p.finditer(whole)}


def quotes_in(text: str) -> list[str] | None:
    """What stands in quotation marks in ``text``, or None when a mark is open."""
    if _QUOTE_SIGNS.search(_QUOTED.sub("", text)):
        return None
    return [next(g for g in m.groups() if g is not None) for m in _QUOTED.finditer(text)]


def _stands_in(quote: Any, sections: Iterable[Mapping[str, Any]]) -> bool:
    return isinstance(quote, str) and bool(re.search(r"\w", quote)) and any(closed_up(quote) in closed_up(s["text"]) for s in sections)


def text_faults(text: str, cited: Mapping[str, Mapping[str, Any]], sources: Sources, outside: bool = False) -> list[str]:
    """What the words of a claim say of the law that the sections it cites do not hold.

    ``outside`` is for a claim that also names a source outside the build (``ogl_publish.decisionsheet``): its words may
    name that source, and a quote may be that source's, which nothing here can look up.
    """
    reasons: list[str] = []
    quotes = quotes_in(text)
    if quotes is None:
        reasons.append("quote_not_closed")
    elif not outside and any(not _stands_in(q, cited.values()) for q in quotes):
        reasons.append("quote_not_in_section")
    if not outside and _OUTSIDE.search(text):
        reasons.append("names_a_source_outside_the_build")
    if _CHAPTER.search(text):
        reasons.append("names_a_chapter")  # a claim cites sections; what a chapter holds is not looked up
    if any(not any(re.search(rf"(?<!\d){n}$", s["number"]) for s in cited.values()) for n in _ARTICLE.findall(text)):
        reasons.append("names_a_section_it_does_not_cite")
    signed = _with_signs(text)
    mentions = sources.mentions(signed, qualifiers=True)
    documents = {s["document_id"] for s in cited.values()}
    for m in mentions:
        if not m.readable:
            reasons.append("section_in_text_not_read")
        elif m.named and not m.documents and m.qualifier:
            reasons.append("act_meant_not_known")
        elif m.named and not m.documents:
            reasons.append("document_not_in_build")
        elif m.named and not documents & set(m.documents):
            reasons.append("names_a_law_it_does_not_cite")
        else:
            within = documents & set(m.documents) if m.named else documents
            if any(not any(s["document_id"] in within and _compact(s["number"]) == n for s in cited.values()) for n in m.numbers):
                reasons.append("names_a_section_it_does_not_cite")
    if _lacks_ledd(signed, cited.values()):
        reasons.append("ledd_not_in_section")
    if _said_gone(signed, mentions, _REPEAL_IN_CLAIM):
        reasons.append("says_repealed_what_stands")  # what a claim cites is in the build and not repealed, or it failed above
    return reasons


def check_claim(claim: Any, sources: Sources, day: str) -> tuple[dict[str, Any] | None, list[str]]:
    """The claim with its citations looked up, and the reasons it fails (none when it passes)."""
    if not isinstance(claim, Mapping) or set(claim) != CLAIM_FIELDS or not isinstance(claim["text"], str) or not claim["text"].strip() \
            or not isinstance(claim["citations"], list) or not all(isinstance(c, Mapping) and set(c) <= CITATION_FIELDS
                                                                 and all(isinstance(v, str) for v in c.values()) for c in claim["citations"]):
        return None, ["claim_not_read"]
    if not claim["citations"]:
        return None, ["claim_without_citation"]
    reasons: list[str] = []
    cited: dict[str, Mapping[str, Any]] = {}
    rows = []
    for citation in claim["citations"]:
        keys, reason = sources.resolve(citation)
        if reason:
            reasons.append(reason)
            continue
        own = [sources.sections[k] for k in keys]
        for s in own:
            state = sources.state(s["document_id"], day)
            if state is None:
                reasons.append("in_force_not_known")
            elif state == "not_in_force":
                reasons.append("document_not_in_force")
            if s["status"] == "repealed":
                reasons.append("section_repealed")
            cited[s["id"]] = s
            rows.append({"section_id": s["id"], "document_id": s["document_id"], "number": s["number"], "quote": citation.get("quote"),
                         "in_force_state": state, "in_force_note": OPEN_STATES.get(state or "")})
        if _lacks_ledd(_with_signs(citation.get("citation") or ""), own):
            reasons.append("ledd_not_in_section")
        if "text_version" in citation and any(fingerprint(s["text"] or "") != citation["text_version"] for s in own):
            reasons.append("section_changed_since_written")
        if "quote" in citation and not _stands_in(citation["quote"], own):
            reasons.append("quote_not_in_section")
    text = claim["text"]
    reasons += text_faults(text, cited, sources)
    return {"text": _spaces(text), "citations": rows}, list(dict.fromkeys(reasons))


def is_day(value: Any) -> bool:
    """A day written YYYY-MM-DD, and one that is in the calendar."""
    try:
        return date.fromisoformat(value).isoformat() == value
    except (TypeError, ValueError):
        return False


def says_model(made: Any) -> bool:
    """Whether ``generated_by`` names the model and its version. A day in the place of the version is no version (issue #976)."""
    return isinstance(made, Mapping) and all(isinstance(made.get(k), str) and made[k].strip() for k in ("model", "version")) and not is_day(made["version"])


def says_model_and_day(made: Any, day: Any) -> bool:
    return says_model(made) and is_day(day)


def marking_faults(draft: Mapping[str, Any]) -> list[str]:
    """What is wrong with how a draft is marked. A draft with a fault here stops the build (AGENTS.md, rule 4)."""
    made = draft.get("generated_by")
    faults = []
    if not isinstance(draft.get("id"), str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,79}", draft["id"]):
        faults.append("id")
    if not says_model(made):
        faults.append("generated_by")
    if draft.get("review_status") != REVIEW_STATUS:
        faults.append("review_status")
    if not is_day(draft.get("written_on")):
        faults.append("written_on")
    # AI changed some of the text after it was written; the mark then says that day too.
    if "edited_on" in draft and not (is_day(draft["edited_on"]) and is_day(draft.get("written_on")) and draft["edited_on"] > draft["written_on"]):
        faults.append("edited_on")
    return faults


def day_nb(iso: str) -> str:
    """A day as the portal writes it everywhere: 24.12.2026."""
    return ".".join(str(int(part)) for part in reversed(iso.split("-")))


def mark(kind: str, generated_by: Mapping[str, str], written_on: str, edited_on: str | None = None) -> str:
    """The words that stand beside the text: that AI wrote it, which model, when, when AI changed it after that, and that nobody has checked it."""
    edited = f", endret av KI {day_nb(edited_on)}" if edited_on else ""
    return f"{MARKS[kind]} ({generated_by['model']} {generated_by['version']}, {day_nb(written_on)}){edited}. Ikke validert."


def check_draft(draft: Mapping[str, Any], sources: Sources) -> tuple[dict[str, Any] | None, list[str]]:
    """``(row, [])`` for a draft that may be shown, or ``(None, reasons)``. The draft is taken whole or not at all."""
    if marking_faults(draft):
        return None, ["marking_not_read"]
    reasons: list[str] = []
    if set(draft) - DRAFT_FIELDS:
        reasons.append("field_not_known")  # a text in a field nothing checks would pass unread
    kind, question, outcome, claims = draft.get("kind"), draft.get("question"), draft.get("outcome"), draft.get("claims")
    if kind not in MARKS or outcome not in OUTCOMES or not isinstance(claims, list) \
            or not (question is None or isinstance(question, str)) or (kind == "answer" and not (question or "").strip()):
        return None, [*reasons, "draft_not_read"]
    day = draft["written_on"]
    findings = premise_findings(question, sources, day)
    if findings and outcome == "answered":
        reasons.append("false_premise_not_corrected")
    if outcome == "declined" and claims:
        reasons.append("declined_with_claims")
    if outcome != "declined" and not claims:
        reasons.append("no_claims")
    checked = []
    for claim in claims:
        row, why = check_claim(claim, sources, day)
        reasons += why
        checked.append(row)
    if reasons:
        return None, list(dict.fromkeys(reasons))
    made = {k: draft["generated_by"][k] for k in ("model", "version")}
    return {"id": draft["id"], "kind": kind, "question": question, "written_on": day, "edited_on": draft.get("edited_on"), "generated_by": made, "review_status": REVIEW_STATUS,
            "outcome": outcome, "premise_findings": findings, "claims": checked, "mark": mark(kind, made, day, draft.get("edited_on"))}, []
