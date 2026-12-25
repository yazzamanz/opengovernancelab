"""A directorate's own comments to the sections of a law, set under each section (issue #191, step 2; issue #152).

Helsedirektoratet publishes some laws and regulations "med kommentarer": under each section, the directorate's
comment on how it reads the section. The connector ``helsedirektoratet`` reads those pages; this step keeps the
comments whose section is in the law graph and puts each one under its section.

- **The words are the directorate's.** Nothing is shortened, summarised or judged here. A comment is shown as the
  directorate wrote it, with the date the directorate gives for its last change and the address of its page.
- **A comment is tied to a section by the link the directorate itself gives** (the Lovdata address in the page's
  markup), never by a guess from the heading. A block with no such link is not read (the connector lists them).
- **A section with no comment here has no comment from these pages.** It does not mean the directorate has not
  written about it elsewhere (in a veileder, a letter or another rundskriv).

**Documents that name a section** (issue #152). Other public bodies publish rundskriv and veiledere that are not set out
by section. A page of such a document gets one row for each section it names, in the same table: what the document is, in
the publisher's own words, and where on the page the section is named. ``comment`` is then empty, and ``quote`` has the
passage that names the section, as the publisher wrote it (issue #456; ``quoting.quotable`` says what can be quoted); the row links to the page. ``ogl_publish.citedin`` says how a page is tied
to a section, and what is not tied. ``DOCUMENTS`` has one entry for each publisher whose documents are read this way.

**A ministry's circular about one section.** Some circulars from the ministries are issued under one paragraph of the law, such as the yearly guidelines
on social assistance (sosialtjenesteloven § 18). regjeringen.no does not answer programs from where the build runs, so their text is kept in the
repository, ``core/publish/sources/ministry_circulars.jsonl``, word for word without the names of those who signed. The circular itself names the
section (``names_the_section_as``), and its number is held against the section's in the build.

**Licence.** Helsedirektoratet states NLOD for the content of its open data APIs (om-oss/apne-data-api). The rundskriv
pages are ordinary web pages, not API content, so the licence is not marked as verified (rule 6). The other publishers state
none. Their words are quoted on the ground ``reuse_basis`` names: they are a public authority's statements on how the law is applied (åndsverkloven § 14).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from .. import citedin, ownnames, quoting
from ..build import PUBLIC_STATEMENTS, Build
from ..tables import Column, Table

INPUT = "helsedirektoratet_commentaries"
COVERS = "the records, in the file's order, without the time of the fetch and the checksum of each page"
ISSUER = "Helsedirektoratet"
ADDRESS_START = "https://www.helsedirektoratet.no/rundskriv/"
# On 21 Dec 2026 the pages held 232 commented sections over five rundskriv; far fewer means the pages were not read whole.
FEWEST_ROWS = 100

MINISTRY = "ministry_circulars"
MINISTRY_FILE = Path(__file__).resolve().parents[2] / "sources" / "ministry_circulars.jsonl"
MINISTRY_ADDRESS = "https://www.regjeringen.no/no/dokumenter/"

LINK_BASES = {"publisher_link": ("asserted", None), "names_the_section": ("asserted", None), "cited_in_text": ("suggested", "unreviewed")}


@dataclass(frozen=True)
class Publisher:
    """A public body whose rundskriv and veiledere are read page by page, and tied to the sections they name."""

    input: str
    issuer: str
    address_start: str
    source: str
    licence: str | None  # None when the publisher states none for these pages
    attribution: str
    fewest_pages: int
    fewest_rows: int
    licence_verified: bool = False
    reuse_basis: str | None = PUBLIC_STATEMENTS  # the ground on which the text is quoted, when no licence is stated (issue #456)
    not_here: str = "the publisher's letters of interpretation and other pages; places where no law is named beside the number; whether a document is still followed"
    letters: bool = False  # letters that may describe a person's case: only sentences on the law in general are quoted (AGENTS.md rule 3)
    from_pdf: bool = False  # the text is read from PDF pages, where a heading or a footnote can run into a sentence
    paragraphs: bool = True  # each passage is a whole paragraph; false when the connector gives sentences or pages (``quoting.is_whole``)
    names: Mapping[str, str] = field(default_factory=dict)  # what the publisher means by a name that another document of the build carries


UDIR = Publisher(
    input="udir_guidance", issuer="Utdanningsdirektoratet", address_start="https://www.udir.no/", source="udir",
    licence=None, attribution="Kilde: Utdanningsdirektoratet",
    # On 22 Dec 2026 Udir's two lists gave 31 documents on 231 pages, and 563 rows.
    fewest_pages=150, fewest_rows=300,
    # In Lovdata's pack a regulation on the training of railway staff carries "opplæringsforskriften" in its title. Udir means the regulation under opplæringslova.
    names={"opplæringsforskriften": "forskrift:2024-06-03-900"})
NAV = Publisher(
    input="nav_guides", issuer="Arbeids- og velferdsdirektoratet", address_start="https://www.nav.no/_/attachment/", source="nav_no",
    licence=None, attribution="Kilde: Arbeids- og velferdsdirektoratet",
    # On 22 Dec 2026 Nav listed three veiledere to sosialtjenesteloven, each one PDF, and they gave 60 rows.
    fewest_pages=3, fewest_rows=30, from_pdf=True, paragraphs=False)
NAV_STATEMENTS = Publisher(
    input="nav_statements", issuer=NAV.issuer, address_start="https://www.nav.no/samarbeidspartner/tolkning-sosialtjenesteloven#", source="nav_no",
    licence=None, attribution=NAV.attribution,
    # On 22 Dec 2026 Nav listed 128 tolkningsuttalelser with a text of their own, and they gave 226 rows.
    fewest_pages=100, fewest_rows=100, not_here="what the letters say of a case, and those that name no law beside the number", letters=True, paragraphs=False)
BUFDIR = Publisher(
    input="bufdir_documents", issuer="Bufdir", address_start="https://www.bufdir.no/fagstotte/produkter/", source="bufdir",
    licence=None, attribution="Kilde: Bufdir (Barne-, ungdoms- og familiedirektoratet)",
    # On 22 Dec 2026 Bufdir listed 69 veiledere, rundskriv and retningslinjer, each on one page, and they gave 1,146 rows.
    fewest_pages=50, fewest_rows=500,
    not_here="guides Bufdir lists that are PDF files or on other sites; places where no law is named beside the number; whether a document is still followed")
BUFDIR_STATEMENTS = Publisher(
    input="bufdir_statements", issuer=BUFDIR.issuer, address_start="https://www.bufdir.no/fagstotte/barnevern-oppvekst/lover-og-regelverk/tolkningsuttalelser", source="bufdir",
    licence=None, attribution=BUFDIR.attribution,
    # On 22 Dec 2026 Bufdir listed 161 tolkningsuttalelser and 3 letters from the ministry, and they gave 339 rows.
    fewest_pages=120, fewest_rows=170, not_here="what the letters say of a case, and those that name no law beside the number", letters=True)
DOCUMENTS = (UDIR, NAV, NAV_STATEMENTS, BUFDIR, BUFDIR_STATEMENTS)

RUNDSKRIV_COMMENT = Table(
    name="rundskriv_comment", sources=(INPUT,),
    description="A public body's document about one section of a law or regulation: a directorate's own comment to it, from a rundskriv "
                "'med kommentarer', in the directorate's words; or a page of a rundskriv or veileder that names the section, with no comment.",
    key=("id",), indexes=(("section_id",), ("document_id",)),
    columns=(
        Column("id", nullable=False, description="issuer, rundskriv, document and section anchor"),
        Column("input", nullable=False, description="the input of the build the row was read from; its licence and attribution are the input's"),
        Column("issuer", nullable=False, description="the public body that published the document"),
        Column("rundskriv", nullable=False, description="the document's short name in the publisher's address"),
        Column("rundskriv_title", description="the rundskriv's own title, as the breadcrumb of the directorate's page names it; empty when the page gave none, and the portal then shows the short name"),
        Column("chapter_heading", description="the first heading of the directorate's page: the chapter the comment stands in; empty when the page gave none"),
        Column("document_id", nullable=False, description="the law or regulation the section is in"),
        Column("section_id", nullable=False, description="the section the comment is to, or that the page names; link_basis says how it is known"),
        Column("heading", nullable=False, description="the section's heading as the directorate's page shows it; for a page that names the section, the heading it is first named under"),
        Column("comment", description="the directorate's comment, as text, in its own words; empty when the row is a page that names the section"),
        Column("comment_characters", "integer", nullable=False, description="the length of the comment in characters; 0 when there is none"),
        Column("last_changed", description="the date the directorate gives for the last change of the page's content; a month (2026-11) when the publisher gives no day"),
        Column("page_url", nullable=False, description="the publisher's page the comment is on, or that names the section"),
        Column("section_url", nullable=False, description="the address of the section on the page, or of the heading it is first named under"),
        Column("link_basis", nullable=False, description="how the row is tied to the section: publisher_link (the publisher's own link to the section at Lovdata), names_the_section (a ministry's circular that says itself which section it is issued under) or "
                                                         "cited_in_text (a citation in the page's text, found by a program)"),
        Column("link_class", nullable=False, description="suggested for cited_in_text, asserted for the others"),
        Column("review_status", description="unreviewed on every row a program tied; a hard check holds it there"),
        Column("cited_as", description="the citation or the link's text as the page writes it; empty for a comment set under the section itself"),
        Column("document_url", description="the front page of the document, when the page is one of its chapters or that page itself; empty for a comment"),
        Column("document_kind", description="what the publisher calls the document (\"Rundskriv\", \"Veiledning\"); it does not say whether the document is binding"),
        Column("published", description="the date the publisher gives for the page's publication"),
        Column("publisher_status", description="the publisher's own word on the document's status (\"Gyldig innhold\")"),
        Column("publisher_notice", description="what a box the publisher has set at the top of the page says of the document being updated or revised, word for word "
                                                "(\"Innholdet er ikke oppdatert i henhold til ny barnevernslov …\"); never this project's judgement"),
        Column("publisher_notice_read", description="the day the page with the notice was read"),
        Column("binding_words", description="the first sentence in which the document itself says whether it is binding, word for word; empty when no such sentence was found"),
        Column("quote", description="the passage of the page that names the section, in the publisher's own words and whole sentences, neither shortened nor changed; "
                                    "empty when none could be quoted so, and always empty for a comment"),
        Column("quote_url", description="the address of the page at the heading the quote stands under; empty when there is no quote"),
        Column("quote_cut", "boolean", description="true when the quote is a part of a longer paragraph, letter or page, so that it is not shown as the whole; empty when there is no quote"),
        Column("section_changed_since", description="the latest day the section was changed after the page was, from Lovdata's note under it; empty when the note names none, "
                                                    "and always empty for a regulation, whose notes are not read"),
    ))
TABLES = (RUNDSKRIV_COMMENT,)


def _lines(path: str | Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text("utf-8").splitlines() if line.strip()]


def records_sha256(path: str | Path) -> str:
    """A checksum of what the records say, not of when the pages were fetched."""
    digest = hashlib.sha256()
    for record in _lines(path):
        digest.update(json.dumps({k: v for k, v in record.items() if k != "provenance"}, sort_keys=True, ensure_ascii=False).encode("utf-8") + b"\n")
    return digest.hexdigest()


def fetched_on(path: str | Path) -> str | None:
    """The day the records were read from the publisher, the earliest when there are more. A day and not a time: the portal shows it."""
    return min((record["provenance"]["retrieved_at"][:10] for record in _lines(path) if not record.get("left_out")), default=None)


def _comments(build: Build, options: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Helsedirektoratet's comments, each set under its section by the directorate itself."""
    records = _lines(build.input(INPUT).path)
    sections = {row["id"] for row in build.rows("section")} if "section" in build.tables else None
    rows, without_comment, not_in_graph = [], [], []
    for record in records:
        if not (record.get("comment") or "").strip():
            without_comment.append(record["id"])
            continue
        if sections is not None and record["section_id"] not in sections:
            not_in_graph.append(record["id"])
            continue
        rows.append({
            "id": record["id"], "input": INPUT, "issuer": ISSUER, "rundskriv": record["rundskriv"],
            "rundskriv_title": " ".join((record.get("rundskriv_title") or "").split()) or None,
            "chapter_heading": " ".join((record.get("chapter_heading") or "").split()) or None, "document_id": record["document_id"],
            "section_id": record["section_id"], "heading": record["heading"], "comment": record["comment"],
            "comment_characters": len(record["comment"]), "last_changed": record.get("last_changed"),
            "page_url": record["page_url"], "section_url": record["section_url"], "link_basis": "publisher_link", **_class("publisher_link"),
            **dict.fromkeys(("cited_as", "document_url", "document_kind", "published", "publisher_status", "publisher_notice", "publisher_notice_read",
                             "binding_words", "quote", "quote_url", "quote_cut", "section_changed_since")),
        })
    fewest = int(options.get("fewest_rundskriv_comments") or FEWEST_ROWS)
    build.check("rundskriv comments: the directorate's pages were read whole", len(rows) >= fewest, f"{len(rows)} comments; at least {fewest}")
    build.check_none("rundskriv comments: every address is the directorate's own page under " + ADDRESS_START,
                     [r["id"] for r in rows if not (r["page_url"].startswith(ADDRESS_START) and r["section_url"].startswith(ADDRESS_START))])
    build.notes["rundskriv_comments"] = {
        "issuer": ISSUER, "comments": len(rows), "sections": len({r["section_id"] for r in rows}),
        "documents": len({r["document_id"] for r in rows}), "by_rundskriv": dict(sorted(Counter(r["rundskriv"] for r in rows).items())),
        "blocks_without_a_comment": len(without_comment), "sections_not_in_the_graph": sorted(not_in_graph),
        "what_is_not_here": "the directorate's veiledere and letters; other directorates' rundskriv; any judgement of what a comment means",
    }
    return rows


def ministries() -> str:
    """The attribution of the circulars in the repository: the ministries that wrote them."""
    return "Kilde: " + " og ".join(dict.fromkeys(r["issuer"] for r in _lines(MINISTRY_FILE)))


def _circulars(build: Build) -> list[dict[str, Any]]:
    """The ministries' circulars that are issued under one section, each whole and under that section."""
    records = _lines(build.input(MINISTRY).path)
    sections = {row["id"]: row["number"] for row in build.rows("section")}
    here = [r for r in records if r["section_id"] in sections]
    build.check_none("ministry circulars: each has its text, its day and the ministry's own address, and names the section it stands under by the number the section has",
                     [r["id"] for r in here if not (r["comment"].strip() and re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["last_changed"]) and r["page_url"].startswith(MINISTRY_ADDRESS)
                                                    and r["names_the_section_as"] in r["comment"] and re.search(rf"§ {re.escape(sections[r['section_id']])}(?!\w| [a-z]\b)", r["names_the_section_as"]))])
    build.notes["ministry_circulars"] = {"circulars": len({r["rundskriv"] for r in here}), "sections_not_in_the_graph": sorted(r["id"] for r in records if r["section_id"] not in sections)}
    empty = dict.fromkeys(c.name for c in RUNDSKRIV_COMMENT.columns)
    return [{**empty, **{k: r[k] for k in ("id", "issuer", "rundskriv", "rundskriv_title", "document_id", "section_id", "heading", "comment", "last_changed", "page_url", "section_url")},
             "input": MINISTRY, "comment_characters": len(r["comment"]), "cited_as": r["names_the_section_as"], "link_basis": "names_the_section", **_class("names_the_section")} for r in here]


def _class(basis: str) -> dict[str, str | None]:
    return dict(zip(("link_class", "review_status"), LINK_BASES[basis], strict=True))


def _pages(build: Build, publisher: Publisher, linker: citedin.Linker, options: Mapping[str, Any]) -> list[dict[str, Any]]:
    """One row for each section each page of a publisher's documents names."""
    lines = _lines(build.input(publisher.input).path)
    pages, not_read = [p for p in lines if not p.get("left_out")], [p for p in lines if p.get("left_out")]
    linker.not_tied.clear()
    linker.refused.clear()
    said: dict[str, str | None] = {}  # by document: its own words on whether it is binding, from any of its pages
    for page in pages:
        # The stored copy has the sentence set out, since it does not hold the text it stands in (scripts/publisher_documents.py).
        own = page["binding_words"] if "binding_words" in page else citedin.binding_words(page["passages"])
        said[page["document_url"]] = None if publisher.letters else said.get(page["document_url"]) or own
    rows, tied_documents = [], set()
    for page in pages:
        # The stored copy has what can be quoted set out, for the same reason. A copy from before issue #456 has none.
        if "binding_words" in page:
            passages = [{**p, "quotes": [q for q in p.get("quotes", ()) if quoting.may_be_quoted(q, publisher.letters, publisher.from_pdf)]} for p in page["passages"]]
        else:
            passages = [{**p, "quotes": (quotes := quoting.quotable(p, publisher.letters, publisher.from_pdf)),
                         "quotes_whole": quoting.is_whole(p, quotes, publisher.paragraphs)} for p in page["passages"]]
        names = {**ownnames.own_names(page.get("names", ()), linker.sources), **publisher.names}
        notice = page.get("publisher_notice")
        for tie in linker.tie(passages, page["last_changed"] or page["published"], names):
            tied_documents.add(page["document_url"])
            quote, under, cut = quoting.first_quote(linker.places[tie["section_id"]]) or (None, None, None)
            number, anchor = tie["section_id"].split(":", 2)[1:]
            rows.append({
                "id": f"{page['id']}:{number}:{anchor}", "input": publisher.input, "issuer": page.get("issuer") or publisher.issuer,
                "rundskriv": page["document_url"].partition("#")[0].rstrip("/").rsplit("/", 1)[-1], "rundskriv_title": page["document_title"],
                "chapter_heading": page["page_title"] if page["page_url"] != page["document_url"] else None,
                "document_id": tie["document_id"], "section_id": tie["section_id"], "heading": tie["heading"] or page["page_title"],
                "comment": None, "comment_characters": 0, "last_changed": page["last_changed"], "page_url": page["page_url"],
                "section_url": page["page_url"] + (f"#{tie['anchor']}" if tie["anchor"] else ""), "link_basis": tie["link_basis"], **_class(tie["link_basis"]),
                "cited_as": tie["cited_as"], "document_url": page["document_url"], "document_kind": page["kind"], "published": page["published"],
                "publisher_status": page["publisher_status"], "publisher_notice": notice,
                "publisher_notice_read": page.get("publisher_notice_read") if notice else None, "binding_words": said[page["document_url"]],
                "quote": quote, "quote_url": page["page_url"] + (f"#{under}" if under else "") if quote else None, "quote_cut": cut,
                "section_changed_since": tie["section_changed_since"],
            })
    what = f"documents from {publisher.issuer}"
    fewest_pages, fewest_rows = (int(options.get(f"fewest_{k}") or v) for k, v in (("guidance_pages", publisher.fewest_pages), ("guidance_rows", publisher.fewest_rows)))
    build.check(f"{what}: the pages were read whole", len(pages) >= fewest_pages and len(rows) >= fewest_rows,
                f"{len(pages)} pages and {len(rows)} rows; at least {fewest_pages} and {fewest_rows}")
    build.check_none(f"{what}: every address is the publisher's own page under {publisher.address_start}",
                     [r["id"] for r in rows if not all(r[k].startswith(publisher.address_start) for k in ("page_url", "section_url", "document_url"))])
    documents = {p["document_url"]: p["document_title"] for p in pages}
    build.notes.setdefault("guidance", {})[publisher.input] = {
        "issuer": publisher.issuer, "documents": len(documents), "pages": len(pages), "rows": len(rows), "rows_with_a_quote": sum(r["quote"] is not None for r in rows), "sections": len({r["section_id"] for r in rows}),
        "by_basis": dict(sorted(Counter(r["link_basis"] for r in rows).items())),
        "documents_tied_to_no_section": sorted(title for url, title in documents.items() if url not in tied_documents),
        "documents_that_say_whether_they_bind": sorted(documents[url] for url, words in said.items() if words),
        "documents_with_a_notice_of_the_publishers_own": sorted({p["document_title"] for p in pages if p.get("publisher_notice")}),
        "pages_not_read": [{"title": p["document_title"], "document_url": p["document_url"], "reason": p["left_out"]} for p in not_read],
        "places_not_tied": dict(sorted(linker.not_tied.items())),
        "what_is_not_here": publisher.not_here,
    }
    return rows


# A citation and nothing else: a document's name of a few words, the signs and numbers, and the words that join them.
_CITATION_ONLY = 160


def words_that_may_not_be_shown(rows: list[dict[str, Any]]) -> list[str]:
    """The rows that would publish words of a letter: anything but its title, theme, date, the citation itself and a sentence on the law in general."""
    letters = {p.input: p for p in DOCUMENTS if p.letters}
    out = []
    for row in rows:
        if row["input"] not in letters:
            continue
        cited = row["cited_as"] or ""
        before = cited.partition("§")[0]
        if row["comment"] or row["binding_words"] or row["quote"] and not quoting.may_be_quoted(row["quote"], letters=True) or "§" not in cited or len(cited) > _CITATION_ONLY or re.search(r"[.!?,;:]\s+\w", before):
            out.append(row["id"])
    return out


def run(build: Build, options: Mapping[str, Any]) -> None:
    given = {i.name for i in build.inputs}
    rows = _comments(build, options) if INPUT in given else []
    rows += _circulars(build) if MINISTRY in given else []
    publishers = [p for p in DOCUMENTS if p.input in given]
    if publishers:
        linker = citedin.Linker(build.rows("document"), build.rows("section"), build.rows("section_change"))
        for publisher in publishers:
            rows += _pages(build, publisher, linker, options)
    build.add(replace(RUNDSKRIV_COMMENT, sources=tuple(n for n in (INPUT, MINISTRY, *(p.input for p in DOCUMENTS)) if n in given)), rows)

    build.check_none("rundskriv comments: no comment is there twice", [k for k, n in Counter(r["id"] for r in rows).items() if n > 1])
    build.check_none("rundskriv comments: the length is the comment's own", [r["id"] for r in rows if r["comment_characters"] != len(r["comment"] or "")])
    build.check_none("rundskriv comments: each comment's section is in its document",
                     [r["id"] for r in rows if not r["section_id"].startswith("section:" + r["document_id"].split(":", 1)[1] + ":")])
    build.check_none("rundskriv comments: a quote is whole sentences from the page's own address, on a row with no comment",
                     [r["id"] for r in rows if len({r[k] is None for k in ("quote", "quote_url", "quote_cut")}) > 1 or r["quote"] and (r["comment"] or not quoting.may_be_quoted(r["quote"])
                                                                                                               or not r["quote_url"].startswith(r["page_url"]))])
    build.check_none("rundskriv comments: no words of a letter are shown but its title, theme, date, citation and a sentence on the law in general", words_that_may_not_be_shown(rows))
    build.check_none("rundskriv comments: a row that a program tied to its section says so, and is unreviewed",
                     [r["id"] for r in rows if (r["link_class"], r["review_status"]) != LINK_BASES[r["link_basis"]] or not (r["comment"] or r["cited_as"])])
