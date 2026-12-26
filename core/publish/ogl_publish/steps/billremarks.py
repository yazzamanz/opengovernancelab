"""What the government's bill says of each section, set under the section it became (issue #574).

A bill (Prop. L, before October 2009 Ot.prp.) has near its end the ministry's remarks to each section it proposes. The
connector ``kudos`` reads the bills at Kudos, DFØ's open collection of public documents, and keeps each remark with its
heading and the headings above it. Lovdata says which bill each act came from (``act_origin``) and which sections each act
made or changed (``section_change``).

**One bill can change many laws, so a number alone is never enough.** A remark is tied to a section only when

- the act the bill led to made or changed that section, and the section has not got its number later, and
- the law is known: the heading names it ("Til barnetrygdloven § 4"), or the nearest heading above that names a law does
  ("6.1 Endringer i passloven"), or no heading names one and the act changes one law only, or is itself the new law. A
  heading that names a law the build does not hold, or one the act did not change, ends the search: the remark gets no row, and
- the titles do not say otherwise. Stortinget gave sections another number in about every fourth new law that was looked at. The
  bill gives the title in the heading or in the proposed text. When a new law has it a few numbers away, the remark follows it
  there, and the row says which number the bill used. When a law was renumbered and no title tells, the remark gets no row.

**It is the government's proposal.** Stortinget may have changed the wording or the numbers before the act was passed, and
later acts may have changed the section since (``section_changed_since``). A program made every tie and no person has checked
them, so each row is ``suggested`` and ``unreviewed``.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

from kudos import bills

from .. import citedin
from ..build import PUBLIC_STATEMENTS, Build
from ..tables import Column, Table
from .legalsources import SUGGESTED, Acts, read_lines

BILLS = "bill_remarks"
REUSE_BASIS = PUBLIC_STATEMENTS  # a proposal of the government on the exercise of public authority; Kudos states no licence
COVERS = "the records, in the file's order, without the time of the fetch"
BILL_START = "https://kudos.dfo.no/dokument/"
FEWEST = 100
NEAR = 12  # sections: further away than this, the same title is taken to be of another section and not of one that was moved
LAW_NAMED = ("in_the_heading", "in_a_heading_above", "only_law_of_the_act", "the_act_is_the_law")

BILL_REMARK = Table(
    name="bill_remark", sources=(BILLS, "law_origin", "laws_pack"),
    description="What the ministry says of a section in the bill behind an act that made or changed it, word for word, as read at Kudos.",
    key=("id",), indexes=(("section_id", "act_date"), ("document_id",)),
    columns=(
        Column("id", nullable=False, description="{the bill's id at Kudos}:{place of the remark in the bill}:{section id}:{act id}"),
        Column("section_id", nullable=False), Column("document_id", nullable=False),
        Column("act_id", nullable=False, description="the act the bill led to"), Column("act_date", nullable=False),
        Column("act_title", description="the act's title in Norsk Lovtidend"),
        Column("made_the_law", "boolean", nullable=False, description="whether the act is the law the section stands in, and not one that changed it"),
        Column("bill", nullable=False, description="the bill, as Lovdata's header writes it"),
        Column("ministry", description="the ministry Kudos names as the bill's owner, by the name it has today"),
        Column("url", nullable=False, description="the bill's page at Kudos, where it was read"),
        Column("file_url", nullable=False, description="the file that was read"),
        Column("publisher_url", description="the bill's own page at regjeringen.no, as Kudos gives it"),
        Column("page", "integer", nullable=False, description="the page of the file the remark starts on, counted from its first"),
        Column("place", "integer", nullable=False, description="the remark's place among those of the bill"),
        Column("heading", nullable=False, description="the heading of the remark"),
        Column("under", description="the headings above it, the outermost first"),
        Column("law_named", nullable=False, description="how the law is known: " + ", ".join(LAW_NAMED)),
        Column("number_in_the_bill", description="the section's number in the bill, when its title shows that it got another in the act; else empty"),
        Column("remark", nullable=False, description="the ministry's remark, word for word, with an empty line between paragraphs"),
        Column("paragraphs_left_out", "integer", nullable=False, description="how many paragraphs of the remark were left out because they seem to name a private person; the page says it beside the text"),
        Column("section_changed_since", description="the day of the newest later act that Lovdata's note under the section names; empty when it names none"),
        Column("link_class", nullable=False), Column("review_status", nullable=False),
    ))

_NUMBER = re.compile(r"(\d+)\s*(LS|L|S)?\b")
_OTHER_LAWS = re.compile(r"\bandre\s+lov|\bendring\w*\s+i\b|\bandre\s+endring", re.IGNORECASE)
_LAW_ABOUT = re.compile(r"\blov(?:en|a)?\s+om\s+([\w -]{4,})", re.IGNORECASE)
# The heading speaks of a number that is gone, or of one the section had before.
_MOVES = re.compile(r"\bblir\b|\bnåværende\b|\bnoverande\b|\bgjeldende\b|\bgjeldande\b|\btidligere\b|\btidlegare\b|\bopphev\w+", re.IGNORECASE)
_REMARKS = re.compile(r"\b(?:merknad|kommentar|særmerknad)", re.IGNORECASE)
_FIRST_NUMBER = re.compile(r"§\s*(\d[\d-]*(?:\s?[a-z]\b)?)")
_NEW = re.compile(r"\b(?:nye?|nytt|endret|endra)\s+(?=§)", re.IGNORECASE)
_REFERS = re.compile(r"\b(?:etter|jf\.?|jfr\.?|i|fra|til|av|med|mot|under|for)\s*$", re.IGNORECASE)
_ONLY_PARTS = re.compile(r"(?:[\s,.;:]|\b(?:og|samt|nytt?|nye|første|fyrste|andre|annet|tredje|fjerde|femte|sjette|sjuende|syvende|siste|ledd|punktum|bokstav\s+[a-zæøå]|nr\.?\s*\d+)\b)*", re.IGNORECASE)
# Words many titles have, that say nothing of which section it is.
_WEAK = frozenset("krav kravet rett retten plikt plikter regler særlige særskilte forhold forholdet mellom ved etter bestemmelser føresegner forskrift forskrifter adgang tilgang med mot for uten under over andre som ikke".split())
_PLAIN = frozenset("""ledd punktum bokstav første fyrste andre annet annen tredje fjerde femte sjette sjuende syvende åttende niende siste nytt ny nye merknad merknader til i og av om mv mm m v
                      endring endringer endringen endringene forslag forslaget paragraf nummer nr eller samt loven lova a b c d e f g h""".split())


def key_of(named: Mapping[str, Any]) -> tuple[str, int, str] | None:
    """(series, number, the year the session began) of a bill Lovdata names; the series is ``ot_prp`` or ``prop``.
    A supplement ("Prop.1 LS Tillegg 1 (2013–2014)") is a document of its own and none of the bills read."""
    if named["kind"] not in ("ot_prp", "prop") or not named["session"] or "tillegg" in named["text"].lower():
        return None
    number = _NUMBER.search(re.sub(r"\(.*$", "", named["text"]))
    return (named["kind"], int(number[1]), named["session"][:4]) if number else None


def _title(text: str | None) -> str:
    """The words after the number of a section, in a heading or a law: small letters, without parts of a section and small words."""
    after = re.sub(r"^.*?§§?\s*\d[\w-]*(?:\s[a-z]\b)?", "", text or "", count=1)
    return " ".join(w for w in re.findall(r"[a-zæøå]+", after.lower()) if w not in _PLAIN)


def _alike(bill: str, law: str) -> float:
    """The part of the shorter title's words that the other has too, as a word that starts alike or as part of a longer one."""
    one, other = sorted(([w for w in title.split() if len(w) >= 4 and w not in _WEAK] for title in (bill, law)), key=len)
    if not one:
        return 0.0
    return sum(any(a[:5] == b[:5] or (len(a) > 5 and a[:7] in b) or (len(b) > 5 and b[:7] in a) for b in other) for a in one) / len(one)


class _Titles:
    """Whether the section that has a number today is the one that had it in the bill, as far as the titles can tell.

    The bill gives a section its title in the heading of the remark, in a heading above it, or in the proposed text. When the
    title is that of another section of the law, Stortinget moved it. In a new law it is then followed to its new number.
    """

    def __init__(self, record: Mapping[str, Any], sections: Mapping[str, str | None], new: bool):
        self.new = new
        self.law = {number: _title("§ 0 " + re.sub(r"^\s*§\s*[\w-]+(?:\s[a-z]\b)?\.?", "", title or "")) for number, title in sections.items()}
        self.order = {number: n for n, number in enumerate(sections)}
        self.proposed: dict[str, set[str]] = defaultdict(set)
        for number, title in record["proposed"] if new else ():
            if words := _title(f"§ 0 {title}"):
                self.proposed[number.lower()].add(words)
        self.renumbered = any(self._moved_to(number, title) for number, titles in self.proposed.items() if len(titles) == 1 for title in titles)

    @staticmethod
    def _same(bill: str, law: str) -> bool:
        return bill == law or (len(bill) >= 12 and law.startswith(bill))  # a title over two lines is given as far as the first

    def _moved_to(self, number: str, title: str) -> str | None:
        """The one other number, close by and in the same chapter, that has this title in the law."""
        if number not in self.order or self._same(title, self.law[number]):
            return None
        there = [n for n, other in self.law.items() if self._same(title, other)]
        near = len(there) == 1 and abs(self.order[there[0]] - self.order[number]) <= NEAR and there[0].split("-")[:-1] == number.split("-")[:-1]
        return there[0] if near else None

    def of(self, remark: Mapping[str, Any], number: str) -> set[str]:
        """The titles the bill gives the section: those of the headings, or else of the proposed text."""
        own = [h for h in (remark["heading"], *remark["under"]) if (m := _FIRST_NUMBER.search(h)) and re.sub(r"\s+", "", m[1]).lower() == number]
        return {t for h in own if (t := _title(h))} or self.proposed.get(number, set())

    def number(self, remark: Mapping[str, Any], number: str) -> tuple[str | None, str]:
        """(the number the section has in the law, "") or (None, why the remark is not tied)."""
        titles, ours = self.of(remark, number), self.law.get(number, "")
        if number not in self.law:
            return number, ""  # and the act did not make or change it
        if not titles or not ours:
            return (None, "law_was_renumbered") if self.renumbered else (number, "")
        if any(self._same(t, ours) for t in titles):
            return number, ""
        for title in sorted(titles):
            if self.new and (there := self._moved_to(number, title)):
                return there, ""
            if any(self._same(title, other) for other in self.law.values()):
                return None, "title_is_another"
        # One word in common is not enough: "Krav til behandlingsgrunnlag" and "Klage ved avslag på krav om sletting" are two sections.
        return (number, "") if max(_alike(t, ours) for t in titles) >= (0.5 if self.renumbered else 0.34) else (None, "title_is_another")


class _Reader:
    """The law and the sections a remark is about, among those one act made or changed."""

    def __init__(self, sources: Any):
        self.sources = sources

    def named(self, heading: str, changed: Iterable[str]) -> tuple[str, ...] | None:
        """The laws a heading names, among those of the build. None when it names no law."""
        laws = [m for m in self.sources.mentions(_NEW.sub("", heading)) if m.named]
        if laws:
            return tuple(sorted({d for m in laws for d in m.documents}))
        if about := _LAW_ABOUT.search(heading):
            words = " ".join(about[1].lower().split()[:3])
            return tuple(d for d in changed if f" om {words}" in " " + self.sources.documents[d]["title"].lower())
        return None

    def law(self, remark: Mapping[str, Any], changed: Mapping[str, set[str]], origin: Mapping[str, Any]) -> tuple[str | None, str]:
        """(the law, how it is known), or (None, why not)."""
        above = remark["under"]
        above = above[next((n for n, h in enumerate(above) if _REMARKS.search(h)), 0):]  # the bill's own title, over the chapter, may name one law of many
        for how, headings in ((LAW_NAMED[0], [remark["heading"]]), (LAW_NAMED[1], above[::-1])):
            for heading in headings:
                if (found := self.named(heading, changed)) is not None:
                    found = tuple(d for d in found if d in changed)
                    return (found[0], how) if len(found) == 1 else (None, "heading_names_a_law_the_act_did_not_change" if not found else "heading_names_several_laws")
        act = origin["act_id"]
        if act in changed and not any(_OTHER_LAWS.search(h) for h in above):
            return act, LAW_NAMED[3]
        if origin["laws_changed"] == 1 and not origin["in_build"] and len(changed) == 1:
            return next(iter(changed)), LAW_NAMED[2]
        return None, "no_heading_names_the_law"

    def sections(self, heading: str) -> list[str]:
        """The numbers a heading gives. A list the reader does not get to the end of gives none, and a section the title only refers to is not one."""
        text = _NEW.sub("", heading)
        found = [m for m in self.sources.mentions(text) if m.numbers]
        numbers = list(found[0].numbers) if found and found[0].readable else []
        for before, mention in zip(found, found[1:], strict=False):
            between = text[before.end:mention.start]
            if _REFERS.search(between):
                break  # "§ 10 Nærmere om opplysningsplikten etter § 9"
            if not _ONLY_PARTS.fullmatch(between) or not mention.readable:
                return []
            numbers += [n for n in mention.numbers if n not in numbers]
        return numbers


def _rows(build: Build, records: list[dict[str, Any]], linker: citedin.Linker) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    by_key: dict[tuple[str, int, str], dict[str, Any]] = {(r["series"], r["number"], r["session"][:4]): r for r in records}
    acts, sources = Acts(build), linker.sources
    reader, origins = _Reader(sources), list(build.rows("act_origin"))
    acts_of: dict[tuple[str, int, str], set[str]] = defaultdict(set)
    for origin in origins:
        for named in origin["named"]:
            if named["part"] == "proposal" and (key := key_of(named)):
                acts_of[key].add(origin["act_id"])
    dates: dict[str, set[str]] = defaultdict(set)
    for change in build.rows("section_change"):
        if change["section_id"] and change["act_id"] and change["role"] != "commencement":
            dates[change["section_id"]].add(change["act_date"] or change["act_id"].partition(":")[2][:10])
    in_order: dict[str, dict[str, str | None]] = defaultdict(dict)  # law -> number -> title, in the law's order
    for section in sorted(sources.sections.values(), key=lambda row: row["ordinal"]):
        if section.get("number"):
            in_order[section["document_id"]].setdefault(re.sub(r"\s+", "", section["number"]).lower(), section.get("title"))
    rows: list[dict[str, Any]] = []
    not_tied: Counter[str] = Counter()
    wanted, used, tied = set(), set(), set()
    for origin in origins:
        act = origin["act_id"]
        changed = acts.of.get(act)
        if not changed:
            continue
        numbers = {(d, re.sub(r"\s+", "", sources.sections[s]["number"]).lower()): s for d, found in changed.items() for s in found if sources.sections[s].get("number")}
        for named in origin["named"]:
            if named["part"] != "proposal" or not (key := key_of(named)):
                continue
            wanted.add(key)
            if (record := by_key.get(key)) is None:
                continue
            if key not in used:  # today's rule for names holds in every build, also before the stored copy is written again
                record = by_key[key] = bills.cleaned(record)
            used.add(key)
            titles_of: dict[str, _Titles] = {}
            for place, remark in enumerate(record["passages"], start=1):
                if not remark["text"]:
                    not_tied["no_text_under_the_heading"] += 1
                    continue
                if _MOVES.search(remark["heading"]):
                    not_tied["heading_speaks_of_a_number_that_is_gone"] += 1
                    continue
                law, how = reader.law(remark, changed, origin)
                if law is None:
                    not_tied[how] += 1
                    continue
                if not (said := reader.sections(remark["heading"])):
                    not_tied["number_not_read"] += 1
                    continue
                titles = titles_of.get(law) or titles_of.setdefault(law, _Titles(record, in_order[law], new=act == law))
                for number in said:
                    now, why = titles.number(remark, number) if len(said) == 1 else (None if titles.renumbered else number, "law_was_renumbered")
                    if now is None:
                        not_tied[why] += 1
                        continue
                    if (section := numbers.get((law, now))) is None:
                        not_tied["act_did_not_make_or_change_it"] += 1
                        continue
                    # A bill that became several acts may use one number for a section of each; then only the title can tell them apart.
                    if how in LAW_NAMED[2:] and len(acts_of[key]) > 1 and not titles.of(remark, number):
                        not_tied["bill_became_several_acts"] += 1
                        continue
                    tied.add(key)
                    later = max((d for d in dates[section] if d > act[4:14]), default=None)
                    rows.append({
                        "id": f"{record['id']}:{place}:{section}:{act}", "section_id": section, "document_id": law, "act_id": act, "act_date": act[4:14], "act_title": origin["title"],
                        "made_the_law": act == law, "bill": named["text"], "ministry": record["ministry"], "url": record["page_url"],
                        "file_url": record["document_url"], "publisher_url": record["publisher_url"], "page": remark["page"], "place": place, "heading": remark["heading"],
                        "under": " / ".join(remark["under"]) or None, "law_named": how, "number_in_the_bill": number if now != number else None, "remark": remark["text"], "paragraphs_left_out": remark["paragraphs_left_out"], "section_changed_since": later, **SUGGESTED,
                    })
    return rows, {"bills_behind_a_change_or_a_law": len(wanted), "of_them_read": len(used), "of_them_with_no_remark_tied": len(used - tied), "places_not_tied": dict(sorted(not_tied.items()))}


def run(build: Build, options: Mapping[str, Any]) -> None:
    lines = read_lines(build.input(BILLS).path)
    records = [r for r in lines if not r.get("left_out")]
    linker = citedin.Linker(build.rows("document"), build.rows("section"), build.rows("section_change"))
    rows, counted = _rows(build, records, linker)
    build.add(BILL_REMARK, rows)
    build.check("bills: they were read", len(records) >= FEWEST, f"{len(records)} bills; at least {FEWEST}")
    build.check_none("bills: every address is the bill's page at Kudos", [r["id"] for r in rows if not r["url"].startswith(BILL_START) or not r["file_url"].startswith(BILL_START)])
    build.check_none("bills: every remark has a heading with a section sign, and text", [r["id"] for r in rows if "§" not in r["heading"] or not r["remark"].strip()])
    build.check_none("bill_remark: no row is there twice", [k for k, n in Counter(r["id"] for r in rows).items() if n > 1])
    build.check_none("bill_remark: every tie says that a program made it and nobody has reviewed it", [r["id"] for r in rows if (r["link_class"], r["review_status"]) != ("suggested", "unreviewed")])
    sessions = sorted(r["session"] for r in records)
    build.notes["bill_remarks"] = {
        "bills_read": len(records), "sessions": [sessions[0], sessions[-1]] if sessions else None, "bills_with_remarks": sum(bool(r["passages"]) for r in records),
        "bills_without_remarks": bills.without_remarks(lines), **counted,
        "rows": len(rows), "sections": len({r["section_id"] for r in rows}), "documents": len({r["document_id"] for r in rows}),
        "by_how_the_law_is_known": dict(sorted(Counter(r["law_named"] for r in rows).items())),
        "what_is_not_here": "acts from before 2001; bills whose remarks have no heading for each section; proposals from members of Stortinget; the general chapters of the bill",
    }


__all__ = ["BILLS", "BILL_REMARK", "COVERS", "REUSE_BASIS", "key_of", "run"]
