"""Nav's tolkningsuttalelser about sosialtjenesteloven: what each is about, when it was given, and the sections it cites.

On the page "Tolkning av sosialtjenesteloven" Arbeids- og velferdsdirektoratet lists its answers to questions about the law,
mostly from statsforvaltere, under "Uttalelser og presiseringer til rundskrivet". Each is one item that folds out, under a theme.

**An answer is a letter, and a letter may describe a case.** So only this is kept:

- the title and the theme, which are Nav's own headings, and the date;
- the sentences that hold a §, for reading citations in the build (``ogl_publish.citedin``). Where the letter has a heading for the
  directorate's own assessment, only the sentences after it: what the asker wrote before it is not the directorate's.

The rest is dropped and counted. The build publishes the title, theme, date, address and citations, and a sentence only when it
speaks of the law in general (``ogl_publish.quoting``, issue #456).
``PERSON`` stops the run at a title that holds a national identity number or says who signed: the 134 titles were read on
22 Dec 2026 and none names a private person, and a new one of that kind is for a person to look at.

An item that only points to another one or to a file is not a statement of its own; it is counted and left out.
"""

from __future__ import annotations

import html
import re
from typing import Any
from urllib.parse import quote

from .guides import LIST_PAGE, MONTHS, LayoutChanged, slug

HEADING_ID = "uttalelser-og-presiseringer-til-rundskrivet"  # up to the next heading of the same level
KIND = "Tolkningsuttalelse"  # the directorate's own word for them in the letters
PERSON = re.compile(r"\b\d{6}\s?\d{5}\b|\bmed\s+(?:vennlig\s+)?hilsen\b|\b(?:herr|fru)\s+[A-ZÆØÅ]", re.IGNORECASE)
SHORTEST = 100  # characters: a shorter item is a pointer ("Se svar om …", "Svar på henvendelse (pdf)")
_ITEM = re.compile(r'(?=<h3[^>]*\bid="|<div[^>]*class="aksel-accordion__item[ "])')
_NOT_TEXT = re.compile(r"<(script|style|svg)\b.*?</\1>", re.DOTALL)
_ASSESSMENT = re.compile(r"<h[3-6][^>]*>(?:(?!</h[3-6]>).)*?(?:direktorat\w*\s*(?:sin|si|sitt)?|vår|vårt)\s+(?:vurdering|svar)(?:(?!</h[3-6]>).)*</h[3-6]>"
                         r"|<h[3-6][^>]*>\s*Svar fra (?:(?!</h[3-6]>).)*</h[3-6]>", re.DOTALL | re.IGNORECASE)
_DATE = re.compile(rf"(?<!datert )(?<!mottatt )(?<!av )(?<!fra )(?<![\d.])(\d{{1,2}})\.\s?(?:(\d{{1,2}})\.\s?|({'|'.join(MONTHS)})\s+)(\d{{4}}|\d{{2}})(?![\d.])", re.IGNORECASE)
_SENTENCE = re.compile(r"(?<=[.!?:])\s+(?=[A-ZÆØÅ«])")


def _text(markup: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def _day(text: str) -> str | None:
    """The letter's own date, at its top. A date the letter gives for the question ("datert 02.05.25") is not it."""
    if not (found := _DATE.search(text[:130])):
        return None
    day, month = int(found[1]), int(found[2]) if found[2] else MONTHS[found[3].lower()]
    year = found[4] if len(found[4]) == 4 else "20" + found[4]
    return f"{year}-{month:02d}-{day:02d}" if 1 <= month <= 12 and 1 <= day <= 31 else None


def _address(anchor: str, title: str) -> str:
    """Nav's page, at the statement: its anchor, or its theme's, and its title for browsers that can go to words on a page."""
    return f"{LIST_PAGE}#{quote(anchor, safe='')}:~:text={quote(title, safe='').replace('-', '%2D')}"


def read_statements(markup: str) -> dict[str, Any]:
    """``records`` one per statement, in the page's order, and what was left out: ``pointers``, and ``sentences_dropped`` of all."""
    heading_two = re.search(rf'<h2[^>]*\bid="{HEADING_ID}"', markup)
    after = re.compile(r"<h2[\s>]").search(markup, heading_two.end()) if heading_two else None
    if not heading_two or not after:
        raise LayoutChanged(f"no heading {HEADING_ID} with another after it on {LIST_PAGE}")
    records, pointers, sentences, kept, from_assessment = [], 0, 0, 0, 0
    theme = theme_id = None
    for part in _ITEM.split(_NOT_TEXT.sub(" ", markup[heading_two.end():after.start()]))[1:]:
        if heading := re.match(r'<h3[^>]*\bid="([^"]+)"[^>]*>(.*?)</h3>', part, re.DOTALL):
            theme_id, theme = html.unescape(heading[1]), _text(heading[2])
            continue
        button = re.search(r"<button.*?</button>", part, re.DOTALL)
        if not button or not theme:
            raise LayoutChanged("a statement without a title or a theme")
        title, body = _text(button[0]), part[button.end():]
        if PERSON.search(title):
            raise LayoutChanged("a title may name a person; a person must look at the page")
        text = _text(body)
        if len(text) < SHORTEST:
            pointers += 1
            continue
        assessment = _ASSESSMENT.search(body)
        from_assessment += bool(assessment)
        cites = [s for s in _SENTENCE.split(_text(body[assessment.end():]) if assessment else text) if "§" in s]
        sentences, kept = sentences + len(_SENTENCE.split(text)), kept + len(cites)
        own = re.search(r'\bid="([^"]+)"', part[:button.start()])
        address, day = _address(html.unescape(own[1]) if own else theme_id, title), _day(text)
        records.append({"id": f"nav:uttalelse:{slug(title)}", "document_url": address, "document_title": title, "page_url": address, "page_title": title,
                        "kind": KIND, "published": day, "last_changed": day, "publisher_status": None,
                        "passages": [{"heading": theme, "anchor": None, "text": s} for s in cites]})
    return {"records": records, "pointers": pointers, "sentences": sentences, "sentences_kept": kept, "sentences_dropped": sentences - kept,
            "from_the_assessment_only": from_assessment}
