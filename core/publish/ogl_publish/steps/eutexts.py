"""What the EU acts that Norwegian law links are, their text in English, and whether the EEA Joint Committee has taken them in (issue #577).

``euacts`` reads which acts the laws and regulations link. This step sets beside each act what the EU Publications Office gives for
it, read by the connector ``eurlex``: the title, the dates, whether it is in force in the EU, and the recitals and articles in English.

**The text is the EU's, not Norwegian law.** It binds in Norway only through the law or regulation that takes it in. It is the act as
first adopted, and later changes are not in it. Annexes are not kept, only their headings. Where the connector did not know the layout,
or there is no text in English, ``text_read`` is false and there are no rows of text: nothing is guessed.

**Whether an act is part of the EEA Agreement** is said only one way. ``taken_in`` means that the operative part of a decision of the EEA
Joint Committee that was read names the act as one it takes in, or that an annex to the Agreement as it was signed lists it
(``original_agreement``). ``no_decision_found`` means that neither was found, and never that the act is outside the Agreement: not every
annex and decision may have been read.
Whether a later decision took the act out again is not read. With no decisions in the build the status is empty.

**Names.** ``designation_no`` is the act's number as Norwegian law writes it ("Forordning (EU) 2016/679"), made from the title by rule, and
only when the number in the title is the act's own CELEX number. ``short_name`` is a name in brackets in the title that says what kind of act
it is ("General Data Protection Regulation"). ``subject`` is the rest of the title after the date. All three are empty when the rule does not fit.

**Private persons.** A recital or an article with a birth date, a passport number or what looks like a person's name is not shown (AGENTS.md
rule 3): its row stays, without the text, and says so in ``withheld``. ``NAMES_READ`` has the names an AI session read and found to be a
company, a programme, or a person named in an official role.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

from law_graph_agent.private_persons import PRIVATE_PERSONS, holds_an_identity

from ..build import Build
from ..eunames import base
from ..tables import Column, Table
from .rundskrivcomments import fetched_on, records_sha256

ACTS, DECISIONS = "eu_acts", "eea_decisions"
INPUTS = (ACTS, DECISIONS)
# EUR-Lex's legal notice: its data may be reused, for commercial and other purposes, when the source is named, unless something else is said (read 24 Dec 2026).
LICENCE = "reuse allowed under Commission Decision 2011/833/EU, unless otherwise stated"
LICENCE_VERIFIED = True  # the publisher says it itself, of the data this reads
REUSE_BASIS = {ACTS: None, DECISIONS: None}
COVERS = "the records, in the file's order, without the time of the fetch"
ADDRESS = "https://eur-lex.europa.eu/"
# The copy is filled over some weeks, a bounded number a run (scripts/publisher_documents.py), so these are the least a first run gives.
FEWEST = {ACTS: 500, DECISIONS: 200}
NAMES_READ: dict[str, str] = {}
TAKEN_IN, NOT_FOUND = "taken_in", "no_decision_found"
KINDS = ("regulation", "directive", "decision", "recommendation", "other")
TAKEN_IN_AS = ("act", "amendment", "unclear")  # the first that fits stands when a decision names an act twice
CELEX = re.compile(r"[0-9CE]\d{4}[A-Z]{1,2}\d{4}(?:\(\d+\))?|1\d{4}[A-Z]+(?:/[A-Z]+)*(?:\d+)?")  # an act, or a treaty as a whole ("12016E")

EU_ACT = Table(
    name="eu_act", sources=(ACTS, "laws_pack", "regulations_pack"),
    description="An EU act some law or regulation links, as the EU Publications Office describes it. One row per act that a record was read for.",
    key=("act",),
    columns=(
        Column("act", nullable=False, description="the act as the links write it, in small letters, without a * or a corrigendum's number at the end"),
        Column("celex", nullable=False, description="the act's number in EUR-Lex"),
        Column("designation_no", description="its number as Norwegian law writes it, made from the title by rule; empty when the rule does not fit"),
        Column("short_name", description="the name in brackets in the title, in English; empty when there is none"),
        Column("subject", description="what the title says after the date, in English"),
        Column("title", description="the whole title in English"), Column("kind", nullable=False),
        Column("adopted"), Column("in_force_in_eu", "boolean", description="as the Publications Office has it; empty when it does not say"),
        Column("end_of_validity"), Column("eea_relevance", "boolean", description="what the EU itself marks; it does not say that the act is taken in"),
        Column("eur_lex_url", nullable=False), Column("consolidated_url", description="the newest version with later changes put in, at EUR-Lex; empty when none is known"),
        Column("text_read", "boolean", nullable=False), Column("recitals", "integer", nullable=False), Column("articles", "integer", nullable=False),
        Column("annexes", "json", nullable=False, description="the headings of the annexes; their text is not kept"),
        Column("parts_not_read", "integer", nullable=False, description="paragraphs of the act's body that no rule of the reader placed"),
        Column("fetched_on", nullable=False),
        Column("eea_status", description="taken_in, or no_decision_found, which does not say that the act is outside the EEA Agreement; empty when the build has no decisions"),
        Column("eea_decisions", "integer", nullable=False, description="how many decisions of the EEA Joint Committee that take it in were found"),
    ))
EU_ACT_TEXT = Table(
    name="eu_act_text", sources=(ACTS, "laws_pack", "regulations_pack"),
    description="A recital or an article of an EU act in English, as first adopted, word for word.",
    key=("act", "place"), indexes=(("act", "ordinal"),),
    columns=(
        Column("act", nullable=False), Column("place", nullable=False, description="the ordinal as five digits, so that the rows sort in the act's order"),
        Column("ordinal", "integer", nullable=False), Column("part", nullable=False, description="recital or article"),
        Column("number"), Column("heading", description="the headings of the act the article stands under"), Column("title", description="the article's own title"),
        Column("text", description="empty only when withheld says why"),
        Column("withheld", description="private_persons when the text holds what tells a private person"),
    ))
EU_ACT_EEA_DECISION = Table(
    name="eu_act_eea_decision", sources=(DECISIONS, ACTS, "laws_pack", "regulations_pack"),
    description="A decision of the EEA Joint Committee whose operative part takes in an EU act that Norwegian law links.",
    key=("act", "decision_celex"), indexes=(("act", "decided"),),
    columns=(
        Column("act", nullable=False), Column("decision_celex", nullable=False), Column("number", description="154/2018"), Column("decided"),
        Column("original_agreement", "boolean", nullable=False, description="an annex to the EEA Agreement as it was signed in 1992, and no decision of the Joint Committee"),
        Column("in_force_from", description="as the connector found it at the Publications Office; empty when it is not known, and for the annexes of the Agreement"),
        Column("conditional", "boolean", nullable=False, description="the decision says it enters into force provided that notifications under Article 103(1) are made"),
        Column("taken_in_as", nullable=False, description="act, amendment (added under another act) or unclear"),
        Column("point", description="the point of the annex to the Agreement, or the points"), Column("title"), Column("url", nullable=False),
    ))
TABLES = (EU_ACT, EU_ACT_TEXT, EU_ACT_EEA_DECISION)

# --- names, made from the title ----------------------------------------------------------------------------------------

_DATE = re.compile(r"\bof\s+(?:the\s+)?\d{1,2}(?:st|nd|rd|th)?\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}\s*,?\s*", re.IGNORECASE)
_BODIES = r"\((?:(?:EU|EC|EEC|Euratom|ECSC|EURATOM)(?:,\s*)?)+\)"
_SORT = r"(?:(?P<how>Implementing|Delegated)\s+)?(?P<sort>Framework\s+Decision|Regulation|Directive|Decision|Recommendation)"
_NUMBERED = re.compile(rf"\b{_SORT}\s+(?P<body>{_BODIES})?\s*(?P<no>No\.?\s*)?(?P<number>\d+/\d+)(?P<after>/[A-Za-z]+)?", re.IGNORECASE)
_NUMBER_FIRST = re.compile(rf"^\s*(?P<number>\d+/\d+)(?P<after>/[A-Za-z]+)?(?P<body>,)?\s*:\s*(?:[A-Z][\w']*\s+(?:and\s+)?)*?{_SORT}\b", re.IGNORECASE)
_NORWEGIAN = {"regulation": "forordning", "directive": "direktiv", "decision": "beslutning", "framework decision": "rammebeslutning", "recommendation": "rekommandasjon"}
_BODY = {"EC": "EF", "EEC": "EØF", "EU": "EU", "EURATOM": "Euratom", "ECSC": "EKSF", "JHA": "JIS", "CFSP": "FUSP"}


def _is_number_of(number: str, celex: str) -> bool:
    """Whether "679/2016" or "2016/679" or "93/13" is the number in the CELEX number."""
    year, serial = int(celex[1:5]), int(re.sub(r"\D.*$", "", celex[5:].lstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZ")))
    one, two = (int(part) for part in number.split("/"))
    return any(n == serial and (y == year or y == year % 100 and year < 2000) for y, n in ((one, two), (two, one)))


def designation(title: str | None, celex: str) -> str | None:
    """The act's number as Norwegian law writes it, or None. The title must give the number that the CELEX number has."""
    if not title:
        return None
    opening = title[:found.start()] if (found := _DATE.search(title)) else title
    named = _NUMBER_FIRST.match(title) or _NUMBERED.search(opening)
    if named is None or not _is_number_of(named["number"], celex):
        return None
    word = _NORWEGIAN[" ".join(named["sort"].lower().split())]
    how = (named["how"] or "").lower()
    word = "gjennomførings" + word if how == "implementing" else "delegert " + word if how == "delegated" else word
    body = ""
    if named["body"] and named["body"] != ",":
        bodies = [_BODY[b.upper()] for b in re.findall(r"[A-Za-z]+", named["body"])]
        body = f" ({', '.join(bodies)})"
    after = ""
    if named["after"]:
        if (short := _BODY.get(named["after"][1:].upper())) is None:
            return None
        after = "/" + short
    return f"{word[0].upper()}{word[1:]}{body}{' nr.' if named.groupdict().get('no') else ''} {named['number']}{after}"


_NOT_A_NAME = re.compile(r"text with|codif|recast|notified|authentic|document|version|\bindividual\b|^\d", re.IGNORECASE)
_A_NAME = re.compile(r"^(?:\w[\w'’&-]*\s+){1,7}(?P<kind>Act|Regulation|Directive|Code|Decision|Law)$|^(?P<first>Regulation|Directive) on\b.{3,80}$", re.IGNORECASE)
_NUMBERED_NAME = re.compile(r"^(?:Rome|Brussels|Dublin|Solvency) [IVX]+[a-z]?$")
_RELEVANCE = re.compile(r"\s*\(?\s*text with eea relevance\s*\.?\s*\)?\s*\.?\s*$", re.IGNORECASE)


def _brackets(text: str) -> Iterator[tuple[int, int]]:
    """Where each outermost bracket starts and ends. One that is never closed is none."""
    depth, start = 0, 0
    for at, sign in enumerate(text):
        if sign == "(":
            start = at if depth == 0 else start
            depth += 1
        elif sign == ")" and depth:
            depth -= 1
            if depth == 0:
                yield start, at + 1


# The name in the bracket is another act's when the title says that this act changes that one, or that it is made under it.
_CHANGES_ANOTHER = re.compile(r"(?:amending|correcting|supplementing|implementing|repealing)\b", re.IGNORECASE)
_UNDER_ANOTHER = re.compile(r"\b(?:in accordance with|for the purposes? of|pursuant to)\s+(?:(?!as regards)[\w()]+\s+){0,3}?(?P<sort>regulation|directive|decision)\b", re.IGNORECASE)


def _of_another(before: str, name: str) -> bool:
    if _CHANGES_ANOTHER.match(before):
        return True
    said = re.search(r"regulation|directive|decision", name, re.IGNORECASE)
    return any(said is None or found["sort"].lower() == said[0].lower() for found in _UNDER_ANOTHER.finditer(before))


def _name(words: str, kind: str) -> str | None:
    words = words.strip(" ‘’'\"“”.")
    if _NOT_A_NAME.search(words):
        return None
    if _NUMBERED_NAME.match(words):
        return words
    found = _A_NAME.match(words)
    if not found:
        return None
    said = (found["kind"] or found["first"]).lower()
    if said in ("regulation", "directive", "decision") and said != kind:
        return None  # another act's name: "amending Regulation … (… Regulation)" in the title of a directive
    return words[0].upper() + words[1:]


def names(title: str | None, kind: str) -> tuple[str | None, str | None]:
    """(short_name, subject) from the title. A name counts at the end of the title, or before the title goes on to what the act amends or repeals."""
    if not title:
        return None, None
    rest = " ".join(title.split())
    dated = _DATE.search(rest)
    subject = rest[dated.end():] if dated else None
    if subject is None:
        return None, None
    short, before = None, None
    while before != subject:  # what stands at the end and is no part of the subject: "(Text with EEA relevance)", "(recast)", the name
        before = subject
        subject = _RELEVANCE.sub("", subject).strip()
        last = list(_brackets(subject))[-1:]
        if last and last[0][1] == len(subject):
            words = subject[last[0][0] + 1:-1]
            if found := _name(words, kind):
                short = short or (None if _of_another(subject[:last[0][0]], found) else found)
            elif not _NOT_A_NAME.search(words):
                break
            subject = subject[:last[0][0]].strip()
    if short is None:
        changes = re.search(r"\b(?:amending|repealing)\b", subject)
        for start, end in _brackets(subject[:changes.start()] if changes else subject):
            if (found := _name(subject[start + 1:end - 1], kind)) and not _of_another(subject[:start], found):
                short, subject = found, " ".join((subject[:start] + subject[end:]).split()).replace(" ,", ",")
                break
    return short, subject.strip(" ,.") or None


# --- the step ------------------------------------------------------------------------------------------------------------


def records(path: str | Path) -> Iterator[dict[str, Any]]:
    with Path(path).open(encoding="utf-8") as lines:
        for line in lines:
            if line.strip():
                yield json.loads(line)


def _eur_lex(celex: str) -> str:
    return f"{ADDRESS}legal-content/EN/TXT/?uri=CELEX:{celex}"


def _decisions(build: Build, linked: set[str]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows, read, wrong, takes_in, conditional, with_text = [], 0, [], 0, 0, 0
    seen: Counter[str] = Counter()
    for record in records(build.input(DECISIONS).path):
        read += 1
        seen[record["celex"]] += 1
        conditional += bool(record["conditional"])
        with_text += record["text_read"]
        if not record["document_url"].startswith(ADDRESS):
            wrong.append(record["id"])
        found: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for taken in record["takes_in"]:
            found[base(taken["celex"])].append(taken)
        takes_in += bool(found)
        for act, taken in found.items():
            if act not in linked:
                continue
            rows.append({
                "act": act, "decision_celex": record["celex"], "number": record["number"], "decided": record["decided"], "original_agreement": record["original_agreement"],
                "in_force_from": None if record["original_agreement"] else record["in_force_from"], "conditional": bool(record["conditional"]), "taken_in_as": min((t["as"] for t in taken), key=TAKEN_IN_AS.index),
                "point": ", ".join(dict.fromkeys(t["point"] for t in taken if t["point"])) or None, "title": record["document_title"], "url": record["document_url"],
            })
    build.check("eea decisions: the decisions were read", read >= FEWEST[DECISIONS], f"{read} decisions; at least {FEWEST[DECISIONS]}")
    build.check_none("eea decisions: no decision is there twice", [c for c, n in seen.items() if n > 1])
    build.check_none("eea decisions: every address is the decision's page at EUR-Lex", wrong)
    return rows, {"decisions_listed": read, "decisions_with_text_read": with_text, "decisions_that_take_in_an_act": takes_in, "decisions_with_a_condition": conditional}


_SIGNED = re.compile(r"^\s*Done at [A-Z][\w-]+(?: \w+)?,", re.MULTILINE)


def run(build: Build, options: Mapping[str, Any]) -> None:
    linked = {base(row["act"]) for row in build.rows("eu_act_document")}
    has_decisions = any(i.name == DECISIONS for i in build.inputs)
    decisions, decision_notes = _decisions(build, linked) if has_decisions else ([], {})
    acts: list[dict[str, Any]] = []
    texts: list[dict[str, Any]] = []
    read, wrong, unknown, empty, withheld = 0, [], [], [], 0
    seen: Counter[str] = Counter()
    found_in = Counter(row["act"] for row in decisions)
    for record in records(build.input(ACTS).path):
        read += 1
        celex, act = record["celex"], base(record["celex"])
        seen[act] += 1
        if not CELEX.fullmatch(celex) or record["kind"] not in KINDS:
            unknown.append(record["id"])
            continue
        if act not in linked:
            continue
        if not record["document_url"].startswith(ADDRESS):
            wrong.append(record["id"])
        short, subject = names(record["document_title"], record["kind"])
        parts = [("recital", r["number"], None, None, r["text"]) for r in record["recitals"]] if record["text_read"] else []
        parts += [("article", a["number"], a.get("heading"), a.get("title"), a["text"]) for a in record["articles"]] if record["text_read"] else []
        if bool(parts) != record["text_read"] or (record["recitals"] or record["articles"]) and not record["text_read"]:
            empty.append(record["id"])
        for ordinal, (part, number, heading, title, text) in enumerate(parts, start=1):
            hold = holds_an_identity("\n".join(filter(None, (title, text))), NAMES_READ)
            withheld += hold
            texts.append({"act": act, "place": f"{ordinal:05d}", "ordinal": ordinal, "part": part, "number": number, "heading": heading,
                          "title": None if hold else title, "text": None if hold else text, "withheld": PRIVATE_PERSONS if hold else None})
        acts.append({
            "act": act, "celex": celex, "designation_no": designation(record["document_title"], celex), "short_name": short, "subject": subject, "title": record["document_title"],
            "kind": record["kind"], "adopted": record["adopted"], "in_force_in_eu": record["in_force_in_eu"], "end_of_validity": record["end_of_validity"],
            "eea_relevance": record["eea_relevance"], "eur_lex_url": record["document_url"], "consolidated_url": _eur_lex(record["consolidated"]) if record["consolidated"] else None,
            "text_read": record["text_read"], "recitals": sum(p[0] == "recital" for p in parts), "articles": sum(p[0] == "article" for p in parts),
            "annexes": record["annexes"], "parts_not_read": record["parts_not_read"], "fetched_on": record["provenance"]["retrieved_at"][:10],
            "eea_status": (TAKEN_IN if found_in[act] else NOT_FOUND) if has_decisions else None, "eea_decisions": found_in[act],
        })
    there = {row["act"] for row in acts}
    build.add(EU_ACT, acts)
    build.add(EU_ACT_TEXT, texts)
    if has_decisions:
        build.add(EU_ACT_EEA_DECISION, [row for row in decisions if row["act"] in there])
    build.check("eu acts: the acts were read", read >= FEWEST[ACTS], f"{read} acts; at least {FEWEST[ACTS]}")
    build.check_none("eu acts: no act is there twice", [act for act, n in seen.items() if n > 1])
    build.check_none("eu acts: every act has a CELEX number and a kind the build knows", unknown)
    build.check_none("eu acts: every address is the act's page at EUR-Lex", wrong)
    build.check_none("eu acts: an act has recitals or articles when its text was read, and none when it was not", empty)
    build.check_none("eu acts: every recital and article has its words, or says why it has not",
                     [(r["act"], r["ordinal"]) for r in texts if bool((r["text"] or "").strip()) == bool(r["withheld"])])
    build.check_none("eu acts: the lines with the place, the date and those who signed are not in the text", [(r["act"], r["ordinal"]) for r in texts if r["text"] and _SIGNED.search(r["text"])])
    if has_decisions:
        build.check_none("eu acts: an act is said to be taken into the EEA Agreement only where a decision that does so is a row",
                         {r["act"] for r in acts if r["eea_status"] == TAKEN_IN} ^ {r["act"] for r in build.rows("eu_act_eea_decision")})
    build.notes["eu_texts"] = {
        "acts_linked": len(linked), "acts_with_a_record": len(acts), "acts_with_text": sum(r["text_read"] for r in acts), "records_read": read,
        "recitals": sum(r["recitals"] for r in acts), "articles": sum(r["articles"] for r in acts), "texts_withheld": withheld,
        "acts_with_parts_not_read": sum(r["parts_not_read"] > 0 for r in acts), "acts_with_a_designation": sum(r["designation_no"] is not None for r in acts),
        "acts_with_a_short_title": sum(r["short_name"] is not None for r in acts), "acts_taken_in": sum(r["eea_status"] == TAKEN_IN for r in acts),
        "acts_with_no_decision_found": sum(r["eea_status"] == NOT_FOUND for r in acts), **decision_notes,
        "what_is_not_here": "the text of annexes; changes made after the act was adopted; a text in Norwegian; acts no law or regulation in the packs links; "
                            "some annexes to the EEA Agreement as it was signed; whether an act was later taken out of the Agreement",
    }


__all__ = ["ACTS", "COVERS", "DECISIONS", "EU_ACT", "EU_ACT_EEA_DECISION", "EU_ACT_TEXT", "FEWEST", "INPUTS", "LICENCE", "LICENCE_VERIFIED", "REUSE_BASIS", "base", "designation", "fetched_on", "names", "records_sha256", "run"]
