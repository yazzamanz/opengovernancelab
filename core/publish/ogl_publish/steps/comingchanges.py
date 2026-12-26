"""What is about to change in laws and central regulations, by date, from Lovdata's own notes and headers (issue #568).

Nothing new is read. Under a section, a chapter, an annex or a whole document Lovdata writes notes such as "Endres ved lov
7 mai 2026 nr. 16 (i kraft 1 jan 2027 iflg. forskrift 25 juni 2026 nr. 1341)", and a document's header says when it applies
from and, for a temporary one, until when. This step gives one row for each part of the law, act and date that lies after the
day of the pack, and one for each change that has no date yet.

**What a note says about time** (``timing``), kept apart because they are not the same:

- ``in_force``: "i kraft 1 jan 2027". The change is law from that day;
- ``effect``: "med virkning fra 1 jan 2027", "med virkning for regnskapsår påbegynt 1 jan 2027", "gjelder for utdanninger som starter
  opp etter 1 aug 2027". The change can be in force already and counts for what happens from that day;
- ``not_decided``: "i kraft fra den tid Kongen bestemmer", or when another change enters into force. There is no date;
- ``not_stated``: the note says that the part will be changed ("Endres ved …") and says nothing the reader knows about when.

A note that says "Endres ved …" with a date that has passed gives no row; the build notes count them. A note in the past tense ("Endret ved …") is read too: Lovdata writes it when the text shown already has the new words.

**What changes** (``change``): ``change``, ``add`` or ``repeal`` as the note's verb says; ``heading`` when the note is about a heading
only; ``starts`` for a law or regulation that is not in force yet, ``starts_in_part`` when some of it is in force and more follows, and the
header does not say which part; ``ends`` when a note or the header gives a day it
applies until; ``amending_act`` for an act that only changes others, is not in force and is named by no note.

**The new words** (``wording``) are the amending act's own, when the act is in the packs. In a law Lovdata marks each change with the part it
changes (``wording_by`` ``mark``). In a regulation it mostly does not, and this step then reads the line that opens the change, "§ 8-1
annet ledd skal lyde:", by its link (``heading``). An act that changes a section on two days has all its changes to the section in both rows; the marks do not
say which belongs to which day.

**A kommune's duties** (``duty``). ``section``: the section is an unreviewed candidate for a duty on a kommune. ``wording``: the new
words are, read by the same rules; a section that is to be added has no text in the pack, so this is the only way it can be
found. ``within``: the note stands on a chapter or a document that has such sections. It says that the change touches a
section with a duty, never that the duty itself changes.

**What this cannot see:** an act Stortinget has passed and Lovdata has not noted, a change only proposed, local regulations.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from law_graph_agent.kept import Kept
from lxml import html as lxml_html
from ogl_ontology.duties import duty_statements
from ogl_ontology.duties.otherwords import other_statements

from ..build import Build
from ..tables import Column, Table
from .euacts import _members

PACKS = ("laws_pack", "regulations_pack")
TIMINGS = ("in_force", "effect", "not_decided", "not_stated")
CHANGES = ("change", "add", "repeal", "heading", "starts", "starts_in_part", "ends", "amending_act")
DUTY = ("section", "wording", "within")
LONGEST_WORDING = 12_000  # characters; a longer one is cut and says so

COMING_CHANGE = Table(
    name="coming_change", sources=PACKS,
    description="A change in a law or central regulation that Lovdata's notes or headers place after the day of the pack, or that has no date yet.",
    key=("id",), indexes=(("date", "id"), ("document_id", "id"), ("section_id",)),
    columns=(
        Column("id", nullable=False, description="20 hex digits of sha256 over the part, the act, the change, the timing and the date"),
        Column("document_id", nullable=False), Column("section_id", description="the section the note stands under, when it is a row of section"),
        Column("part", description="what the note stands under, as the pack names it: § 3-1, a chapter's or an annex's heading. Null for the whole document"),
        Column("stands_under", nullable=False, description="section, chapter (also an annex or a part), document or header"),
        Column("change", nullable=False, description=", ".join(CHANGES)),
        Column("timing", nullable=False, description=", ".join(TIMINGS)),
        Column("date", description="YYYY-MM-DD, always after in_force_as_of of the document. Null when no date is given"),
        Column("decided_by", description="with not_decided: who the note says decides, as written, for example Kongen; null when it hangs on something else"),
        Column("act_id", description="the act that makes the change, law:… or forskrift:…; null when the change is in the document's own header"),
        Column("act_title", description="its title, when it is in the packs"),
        Column("act_in_build", "boolean", nullable=False, description="whether the act is a document of this build"),
        Column("note", nullable=False, description="Lovdata's words: the part of the note about this act, or the header's field. When the note lists several acts, its verb is set before each"),
        Column("change_itself", description="changed or repealed when the note says that the change has itself been, or will be, changed or repealed before it applies"),
        Column("wording", "json", nullable=False, description="what the act says about this part: {says, words} for each change; empty when the act is not in the packs or does not mark it"),
        Column("wording_by", description="how the act's words were tied to the part: mark (Lovdata's marking in the act) or heading (this step's reading of the line that opens the change); null without words"),
        Column("wording_cut", "boolean", nullable=False, description=f"the words were longer than {LONGEST_WORDING} characters and are cut"),
        Column("duty", description="section, wording or within: how the change touches a section that may put a duty on a kommune; null when it does not, or the build has no duties"),
        Column("duty_levels", "json", nullable=False, description="kommune, fylkeskommune or both: whom those sections name"),
        Column("duty_sections", "json", nullable=False, description="the sections of this build that are such candidates and stand in the part"),
    ))
TABLES = (COMING_CHANGE,)

_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "mai", "jun", "jul", "aug", "sep", "okt", "nov", "des"), start=1)}
_DAY = r"(\d{1,2})\.?\s+(jan|feb|mar|apr|mai|jun|jul|aug|sep|okt|nov|des)[a-z]*\.?\s+(\d{4})"
_DATE = re.compile(_DAY, re.IGNORECASE)
_ACT = re.compile(_DAY + r"\s+nr\.?\s*(\d+)", re.IGNORECASE)
_NR = re.compile(r"\s+nr\b")
_DECIDES = re.compile(r"\b(?:fr[aå] den ti[a-zæøå]*|når)\s+(?P<who>[^,.;()]{1,60}?)\s+(?:bestemmer|bestemme|fastset(?:ter|t)?|avgjer|avgjør)\b", re.IGNORECASE)
_HANGS_ON = re.compile(r"\b(?:i kraft|ikr\.)\s+(?:når|samtidig|frå same tid|fra samme tid)\b", re.IGNORECASE)
_UNTIL = re.compile(r"\b(?:til og med|gjelder til|gjeld til|fram til|inntil|opphører)\s*$", re.IGNORECASE)
_EFFECT = re.compile(r"\bvirkning|\bverknad|\bvirking|\bpåbegynt|\bstarter opp\b|\bgjelder (?:for|fra)\b", re.IGNORECASE)
_IN_FORCE = re.compile(r"\bkraft\b|\bkrat\b|\bikr\b|\bikraft|\biverk", re.IGNORECASE)
_AND = re.compile(r"^\s*(?:,|og|/|,\s*og)?\s*$")
_ITSELF = re.compile(r"\bendring(?:en|a)?\s+(?:er\s+|vert\s+|blir\s+)?(?P<how>endr|oppheve?)", re.IGNORECASE)
# The verb of a clause. In the present tense the change is still to come; in the past the text shown has it already.
_VERB = re.compile(r"\b(?:(?P<coming>(?:vert|blir|skal)\s+(?:endra|endret|oppheva|opphevet|tilføyd|føyd til|tilføya)|endres|endrast|oppheves|opphevast|tilføyes|føyes til)|"
                   r"(?P<done>endret|endra|opphevet|oppheva|tilføyd|føyd til|tilføya))\b", re.IGNORECASE)
_HEADING = re.compile(r"(?:overskrift\w*|tittel\w*)\s*$", re.IGNORECASE)
_HEADER_UNTIL = re.compile(r"\s[–—-]\s+(\d{4}-\d{2}-\d{2})")
_ISO = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_SAYS_CHANGE = re.compile(r"\b(?:lyde|lyda|opphev\w*|blir|vert|utgår|endres|endrast|slettes|strykes|tilføyes)\b.{0,80}$", re.IGNORECASE)
_LEFT_OUT = re.compile(r"^[\s–—-]*$")  # "– – –": Lovdata has left out what is in force already
_HREF = re.compile(r"^(?P<kind>lov|forskrift)/(?P<date>\d{4}-\d{2}-\d{2})(?:-(?P<number>\d+))?(?:/(?P<rest>.*))?$")
_AMENDS = re.compile(r"^(?:midlertidig\s+)?(?:lov|forskrift|vedtak|delegering\w*)\b.{0,40}?\b(?:endring\w*|oppheving\w*|opphevelse\w*)\b", re.IGNORECASE)


def _iso(day: str, month: str, year: str) -> str:
    return f"{year}-{_MONTHS[month[:3].lower()]:02d}-{int(day):02d}"


def _document_id(kind: str, date: str, number: str | None) -> str:
    return f"law:{date}-{int(number or 0)}" if kind == "lov" else f"forskrift:{date}" + (f"-{number}" if number else "")


def _norm(part: str) -> str:
    return re.sub(r"[\s.]+", "", part).lower()


def _times(said: str) -> list[tuple[str, str | None, str | None]]:
    """What the words after an act say of time: (timing or "until", date, who decides), in order."""
    found: list[tuple[str, str | None, str | None]] = []
    before, last = 0, None
    for date in _DATE.finditer(said):
        words = said[before:date.start()]
        before = date.end()
        if _NR.match(said[date.end():]):  # an act: "iflg. res. 18 des 2026 nr. 2989"
            last = None
            continue
        kind = ("until" if _UNTIL.search(words) else "effect" if _EFFECT.search(words) and not _IN_FORCE.search(words[_last(_EFFECT, words):]) else
                "in_force" if _IN_FORCE.search(words) else last if _AND.match(words) else None)
        if kind:
            found.append((kind, _iso(*date.groups()), None))
        last = kind
    if who := _DECIDES.search(said):
        found.append(("not_decided", None, " ".join(who["who"].split())))
    elif _HANGS_ON.search(said):  # a date there is of what it hangs on: "i kraft samtidig som endringene av 30. september 2015 i …"
        found = [("not_decided", None, None)]
    return found


def _last(pattern: re.Pattern[str], words: str) -> int:
    return max((m.end() for m in pattern.finditer(words)), default=0)


def _parenthesis(text: str, depths: list[int], at: int) -> str:
    """The parenthesis that stands right after the place ``at``, with the space before it, or nothing."""
    if not re.match(r"\s*\(", text[at:]):
        return ""
    end = next((i for i in range(at, len(text)) if text[i] == ")" and depths[i] == 0), len(text) - 1)
    return text[at:end + 1]


def read_note(text: str, links: Iterable[tuple[int, str]] = ()) -> list[dict[str, Any]]:
    """The acts a note names as those that change the part, each with what the note says of when. ``links`` are (place, href) in the text."""
    depth, depths = 0, []
    for character in text:
        if character == ")":
            depth = max(0, depth - 1)
        depths.append(depth)
        if character == "(":
            depth += 1
    acts = [m for m in _ACT.finditer(text) if depths[m.start()] == 0]
    out: list[dict[str, Any]] = []
    verb, clause_from = None, 0
    for act in acts:
        clause = text[clause_from:act.start()]
        outside = "".join(c if depths[clause_from + i] == 0 and c != ")" else " " for i, c in enumerate(clause))
        if verbs := list(_VERB.finditer(outside)):
            verb = verbs[-1]
            word, coming = verb.group(0).lower(), bool(verb["coming"])
            change = "repeal" if "opphev" in word else "add" if "tilføy" in word or "føy" in word else "change"
            if _HEADING.search(outside[:verb.start()]):
                change = "heading"
            starts = clause_from + verb.start()
        elif not verb:
            clause_from = act.end()
            continue
        said = _parenthesis(text, depths, act.end())
        href = next((h for at, h in links if act.start() - 40 <= at <= act.end() and (m := _HREF.match(h)) and m["date"] == _iso(*act.groups()[:3]) and m["number"] == act[4]), None)
        kind = _HREF.match(href)["kind"] if href else "forskrift" if re.search(r"forskrift\w*\s*$", outside) else "lov"  # type: ignore[index]
        itself = _ITSELF.search(said)
        lead = " ".join(text[starts:act.start()].split()) if verbs else f"{verb.group(0)} ved {'lov' if kind == 'lov' else 'forskrift'}"
        out.append({"act": _document_id(kind, _iso(*act.groups()[:3]), act[4]), "change": change, "coming": coming, "times": _times(said),
                    "itself": None if not itself else "repealed" if itself["how"].lower().startswith("opph") else "changed",
                    "words": " ".join(f"{lead} {text[act.start():act.end()]} {said}".split())})
        clause_from = act.end() + len(said)
    return out


def _classes(element: Any) -> set[str]:
    return set((element.get("class") or "").split())


def _with_links(element: Any) -> tuple[str, list[tuple[int, str]]]:
    """The element's text with one space between words, and where each link begins in it."""
    pieces: list[str] = []
    links: list[tuple[int, str]] = []

    def put(words: str | None) -> None:
        for character in words or "":
            if character.isspace():
                if pieces and pieces[-1] != " ":
                    pieces.append(" ")
            else:
                pieces.append(character)

    def walk(node: Any) -> None:
        if node.tag == "a":
            links.append((len(pieces), node.get("href") or ""))
        put(node.text)
        for child in node:
            if isinstance(child.tag, str):
                walk(child)
            put(child.tail)

    walk(element)
    return "".join(pieces).strip(), links


def _text(element: Any) -> str:
    return " ".join(element.text_content().split())


_BLOCKS = {"article", "p", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6"}


def _lines(element: Any) -> list[str]:
    """The text of a change, one line for each innermost block; the cells of a table's row stand on one line."""
    out: list[str] = []
    buffer: list[str] = []
    sign = ""  # a list point's letter or number, set before the point's first words

    def flush() -> None:
        nonlocal sign
        if words := " ".join("".join(buffer).split()):
            out.append(f"{sign} {words}" if sign else words)
            sign = ""
        buffer.clear()

    def walk(node: Any) -> None:
        nonlocal sign
        block = node.tag in _BLOCKS
        if block:
            flush()
        if node.tag == "li" and (name := node.get("data-name")):
            sign = name
        buffer.append(node.text or "")
        for child in node:
            if isinstance(child.tag, str) and "changesToParent" not in _classes(child):
                walk(child)
            buffer.append(" " if node.tag == "tr" else "")
            buffer.append(child.tail or "")
        if block:
            flush()

    walk(element)
    flush()
    return out


def _by_headings(main: Any) -> list[dict[str, Any]]:
    """The changes an act makes, when Lovdata has not marked them: a line such as "§ 8-1 annet ledd skal lyde:" with its own link to
    the section, and what stands under it until the next such line. Regulations are written this way."""
    out: list[dict[str, Any]] = []
    for holder in [main, *main.iter("section")]:
        now: dict[str, Any] | None = None
        for block in holder:
            classes = _classes(block)
            if block.tag == "section" or block.tag in ("h1", "h2", "h3", "h4", "footer") or classes & {"legalArticle", "changesToParent"}:
                now = None
                continue
            if "defaultP" in classes:
                lines = _lines(block) or [""]
                says, under = lines[0], lines[1:]  # a list can stand inside the block of its opening line
                paths = [h for a in block.iter("a") if (m := _HREF.match(h := a.get("href") or "")) and m["rest"] and next(p for p in a.iterancestors() if p.tag in _BLOCKS) is block]
                if _SAYS_CHANGE.search(says):
                    now = {"paths": sorted(set(paths)), "says": says, "words": under} if paths else None
                    if now:
                        out.append(now)
                    continue
                if _LEFT_OUT.match(says):
                    continue
            if now is not None:
                now["words"] += _lines(block)
    return out


def read_file(item: tuple[str, str]) -> dict[str, Any] | None:
    """The document's header, the notes that can say something of the future, and the parts it marks as changed in other documents."""
    name, markup = item
    root = lxml_html.document_fromstring(markup.encode("utf-8"), parser=lxml_html.HTMLParser(encoding="utf-8"))
    main = root.find(".//main")
    field = {dd.get("class"): dd for dd in root.iter("dd")}
    refid = _HREF.match(_text(field["refid"])) if "refid" in field else None
    if main is None or refid is None:
        return None
    notes, changes = [], []
    for element in main.iter("article"):
        classes = _classes(element)
        if "changesToParent" in classes:
            text, links = _with_links(element)
            parent = element.getparent()
            kind = "document" if parent is main else "section" if "legalArticle" in _classes(parent) else "chapter" if parent.tag == "section" else None
            if kind is None:  # a note in an amending act on the text for later: its own changes, not the law's
                continue
            found = [a for a in read_note(text, links) if a["coming"] or a["times"]]
            if not found:
                continue
            heading = next((x for x in parent if x.tag in ("h1", "h2", "h3", "h4", "h5", "h6")), None)
            title = "".join(x.text_content() for x in heading if "legalArticleValue" in _classes(x)) if kind == "section" and heading is not None else _text(heading) if heading is not None else ""
            notes.append({"under": kind, "anchor": parent.get("id"), "path": _norm((parent.get("data-lovdata-url") or "").rpartition("/")[2]), "data_name": _norm(parent.get("data-name") or ""),
                          "part": None if kind == "document" else " ".join(title.split()).rstrip(".")[:200] or parent.get("data-name"), "acts": found,
                          "inside": [a.get("id") for a in parent.iter("article") if "legalArticle" in _classes(a)] if kind == "chapter" else []})
        elif "change" in classes:
            paths = {p for how in ("change", "add-new", "move", "repeal") for value in [element.get(f"data-{how}-part")] if value for pair in value.split() for p in pair.split(";;")}
            if paths and (lines := _lines(element)):
                changes.append({"paths": sorted(paths), "says": lines[0], "words": lines[1:]})
    marked = bool(changes)
    return {"document": _document_id(refid["kind"], refid["date"], refid["number"]), "file": name, "notes": notes, "changes": changes if marked else _by_headings(main), "marked": marked}


def _wording(changes: Iterable[Mapping[str, Any]], document: str, note: Mapping[str, Any]) -> tuple[list[dict[str, Any]], bool]:
    """What an act says about the part a note stands under, and whether it was cut."""
    found, length, cut = [], 0, False
    for change in changes:
        for path in change["paths"]:
            target = _HREF.match(path)
            if not target or _document_id(target["kind"], target["date"], target["number"]) != document:
                continue
            unit = _norm((target["rest"] or "").split("/")[0])
            if note["under"] == "document" and unit or note["under"] != "document" and unit not in {note["path"], note["data_name"], note["path"].replace("kapittel_", "kap")} - {""}:
                continue
            words = []
            for line in change["words"]:
                if length + len(line) > LONGEST_WORDING:
                    cut = True
                    break
                length += len(line)
                words.append(line)
            found.append({"says": change["says"][:1000], "words": words})
            break
        if cut:
            break
    return found, cut


def _levels(rows: Iterable[Mapping[str, Any]]) -> list[str]:
    return sorted({level for r in rows for level in str(r["levels"]).split("+")})


def run(build: Build, options: Mapping[str, Any]) -> None:
    documents = {r["id"]: r for r in build.rows("document")}
    sections = {r["id"] for r in build.rows("section")}
    in_document: dict[str, list[str]] = defaultdict(list)
    duties: dict[str, Mapping[str, Any]] = {}
    has_duties = "duty_candidate" in build.tables
    for table in ("duty_candidate", "more_duty"):
        for r in build.rows(table) if table in build.tables else ():
            duties.setdefault(r["section_id"], r)
    for section in duties:
        in_document[duties[section]["document_id"]].append(section)

    files: dict[str, dict[str, Any]] = {}
    unread = late = 0
    for name in PACKS:
        for found in Kept.from_environment(f"coming-changes-{name.replace('_', '-')}", [Path(__file__)]).each(_members(Path(build.input(name).path)), read_file):
            if found is None:
                unread += 1
            # Two files can give one document (the Constitution in bokmål and nynorsk). The one the graph was made from is read.
            elif documents.get(found["document"], {}).get("source_path") in (None, found["file"]):
                files[found["document"]] = found

    rows: dict[str, dict[str, Any]] = {}

    def put(document: str, *, under: str, part: str | None, change: str, timing: str, date: str | None, note: str, act: str | None = None, section: str | None = None,
            who: str | None = None, itself: str | None = None, wording: tuple[list[dict[str, Any]], bool] = ([], False), inside: list[str] | None = None) -> None:
        touched = [s for s in (inside if inside is not None else [section] if section else []) if s in duties]
        levels, how = _levels(duties[s] for s in touched), None
        if change != "heading" and has_duties:
            if touched:
                how = "section" if section else "within"
            elif new := [s for piece in wording[0] for line in piece["words"] for s in (duty_statements(line, document) or other_statements(line, document))]:
                how, levels = "wording", sorted({level for s in new for level in s["levels"]} or {"kommune"})
        key = "\n".join((document, section or f"{under} {part}", act or "", change, timing, date or "", note if not (act or date) else ""))
        row = {"id": hashlib.sha256(key.encode()).hexdigest()[:20], "document_id": document, "section_id": section, "part": part, "stands_under": under, "change": change, "timing": timing,
               "date": date, "decided_by": who, "act_id": act, "act_title": documents[act]["title"] if act in documents else None, "act_in_build": act in documents, "note": note,
               "change_itself": itself, "wording": wording[0], "wording_by": ("mark" if files[act]["marked"] else "heading") if wording[0] and act else None, "wording_cut": wording[1], "duty": how, "duty_levels": levels if how else [], "duty_sections": sorted(touched) if how else []}
        rows.setdefault(row["id"], row)

    named: set[str] = set()
    for document, file in files.items():
        if document not in documents:
            continue
        as_of = documents[document]["in_force_as_of"]
        lov_id = document.split(":", 1)[1]
        for note in file["notes"]:
            section = f"section:{lov_id}:{note['anchor']}" if note["under"] == "section" else None
            section = section if section in sections else None
            inside = in_document[document] if note["under"] == "document" else [f"section:{lov_id}:{a}" for a in note["inside"]] if note["under"] == "chapter" else None
            for act in note["acts"]:
                ahead = [t for t in act["times"] if t[1] and t[1] > as_of or t[0] == "not_decided"]
                if act["coming"] and not act["times"]:
                    ahead = [("not_stated", None, None)]
                if "uaktuell" in act["words"]:  # Lovdata's word for a change that will not come
                    ahead = []
                late += bool(act["coming"] and act["times"] and not ahead)
                if ahead:
                    named.add(act["act"])
                wording = _wording(files.get(act["act"], {"changes": ()})["changes"], document, note) if ahead else ([], False)
                for kind, date, who in ahead:
                    put(document, under=note["under"], part=note["part"], section=section, inside=inside, act=act["act"], date=date, who=who, note=act["words"], itself=act["itself"],
                        change="ends" if kind == "until" else act["change"], timing="in_force" if kind == "until" else kind, wording=wording if kind != "until" else ([], False))

    for document, row in documents.items():
        raw, as_of = (row["date_in_force_raw"] or "").strip(), row["in_force_as_of"]
        if not raw or not as_of:
            continue
        amends = bool(_AMENDS.match(row["title"] or ""))
        if amends and document in named:
            continue  # its changes stand under what it changes
        field = f"I kraft fra: {raw}"
        ends = _HEADER_UNTIL.findall(raw)
        starts = sorted({d for d in _ISO.findall(_HEADER_UNTIL.sub("", raw)) if d > as_of})
        starts_before = any(d <= as_of for d in _ISO.findall(_HEADER_UNTIL.sub("", raw)))
        here = None if amends else in_document[document]
        for date in starts:
            put(document, under="header", part=None, change="amending_act" if amends else "starts" if not starts_before and len(starts) == 1 else "starts_in_part", timing="in_force", date=date, note=field, inside=here)
        if not starts and row["in_force_state"] == "not_in_force":
            who = re.search(r"\b(\w+)\s+(?:bestemmer|fastset)", raw)
            put(document, under="header", part=None, change="amending_act" if amends else "starts", timing="not_decided", date=None, who=who[1] if who else None, note=field, inside=here)
        for date in sorted({d for d in ends if d > as_of}):
            put(document, under="header", part=None, change="ends", timing="in_force", date=date, note=field, inside=here)

    out = sorted(rows.values(), key=lambda r: (r["date"] or "9999", r["document_id"], r["id"]))
    tables = PACKS + (("kommune_duties",) if has_duties else ())
    build.add(Table(**{**{f: getattr(COMING_CHANGE, f) for f in ("name", "description", "key", "indexes", "columns", "search")}, "sources": tables}), out)

    build.check_none("coming changes: every date is after the day of the pack", [r["id"] for r in out if r["date"] and r["date"] <= documents[r["document_id"]]["in_force_as_of"]])
    build.check_none("coming changes: a row has a date exactly when its timing is one of a date", [r["id"] for r in out if (r["date"] is not None) != (r["timing"] in ("in_force", "effect"))])
    build.check_none("coming changes: every section stands in the document of its row", [r["id"] for r in out if r["section_id"] and not r["section_id"].startswith(f"section:{r['document_id'].split(':', 1)[1]}:")])
    build.check_none("coming changes: every timing, change and duty is one of those named", [r["id"] for r in out if r["timing"] not in TIMINGS or r["change"] not in CHANGES or r["duty"] not in (None, *DUTY)])
    build.notes["coming_changes"] = {
        "rows": len(out), "by_timing": dict(sorted(Counter(r["timing"] for r in out).items())), "by_change": dict(sorted(Counter(r["change"] for r in out).items())),
        "documents_and_dates": len({(r["document_id"], r["date"]) for r in out if r["date"]}),
        "touch_a_possible_duty": dict(sorted(Counter(r["duty"] for r in out if r["duty"]).items())) if has_duties else None,
        "with_the_new_words": sum(bool(r["wording"]) for r in out), "files_not_read": unread,
        "notes_that_say_will_change_with_a_date_that_has_passed": late,
        "what_is_not_here": "acts passed that Lovdata has not noted; proposals; local regulations; which of an act's changes to a section belongs to which day",
    }
