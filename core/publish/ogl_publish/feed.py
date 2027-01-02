"""A feed of the documents changed last, for those who own a form or a service that rests on them (issue #120).

The feed is written with the plain files (``feed/changes.xml``; with forms in the build also
``feed/changes-with-forms.xml``, which holds only documents some form states as legal basis). It is Atom 1.0 and says
what the list "Sist endrede lover og forskrifter" says: which document, which act its header names as the one that
changed it last, when that change took effect, and how many forms rest on the document.

It is made from the build alone, so the same build gives the same feed, byte for byte: an entry's time is the day
the header gives for the change and the feed's time is the newest of those, never the time of writing. The feed
does not know what day it is read, so it says "gjelder fra" and never that a change has taken effect: the header's
day can lie ahead. An entry's id is the document, the day and the acts, and holds no address: it is the same
wherever the folder is served, so a reader's feed program shows a new entry when a document is changed again and
nothing new on a night when Lovdata changed nothing, or when the site moves.

For a law the entry also names the sections whose note names the changing act (``changed_section``), and which of
them a form states as legal basis. That is Lovdata's note, read from the pack of one day: a section the act
repealed whole can be gone from the pack and is then not named.

What it is not: a notice of what the change said (the packs hold the law as it stands).
"""

from __future__ import annotations

import sqlite3
from typing import Any
from urllib.parse import quote
from xml.sax.saxutils import escape, quoteattr

from .address import NAME, REPOSITORY, feed_site
from .api import section_head

ENTRIES = 200
# A tag URI (RFC 4151) for entry ids: this project's repository on GitHub and the day the feed was first made.
_HOST, _, _PATH = REPOSITORY.partition("://")[2].partition("/")
TAG = f"tag:{_HOST},2026-12-20:{_PATH}"
TITLE = f"{NAME}: sist endrede lover og forskrifter"
TITLE_WITH_FORMS = f"{NAME}: endrede lover og forskrifter som skjemaer hviler på"
KIND = {"law": "Lov", "forskrift": "Forskrift"}


def _rows(db: sqlite3.Connection, with_forms: bool, only_with_forms: bool) -> list[dict[str, Any]]:
    """One row per document and day: the acts of one change are gathered, as the header names them together."""
    forms = ('(SELECT COUNT(DISTINCT form_id) FROM "form_link" WHERE to_document_id = c.document_id)' if with_forms else "NULL")
    found = db.execute(
        f'SELECT c.document_id, c.in_force, c.act_href, c.act_id, c.ordinal, d.kind, d.title, d.short_title, d.referred_by_others, {forms} AS forms '
        'FROM "document_change" AS c JOIN "document" AS d ON d.id = c.document_id WHERE c.in_force IS NOT NULL '
        "ORDER BY c.in_force DESC, c.document_id, c.ordinal").fetchall()
    entries: dict[tuple[str, str], dict[str, Any]] = {}
    for row in found:
        entry = entries.setdefault((row["document_id"], row["in_force"]), {**dict(row), "acts": [], "act_ids": []})
        entry["acts"].append(row["act_href"])
        entry["act_ids"].append(row["act_id"])
    kept = [e for e in entries.values() if not only_with_forms or e["forms"]]
    return kept[:ENTRIES]


NAMED = 12  # sections named in one entry; the rest are counted


def _changed(db: sqlite3.Connection, document: str, acts: list[str]) -> list[dict[str, Any]]:
    """The sections of the document whose note names one of the acts, in the law's own order, each once."""
    marks = ", ".join("?" for _ in acts)
    return [dict(r) for r in db.execute(
        f'SELECT s.number, MAX(COALESCE(x.forms, 0)) AS forms FROM "changed_section" AS x JOIN "section" AS s ON s.id = x.section_id '
        f"WHERE x.document_id = ? AND x.act_id IN ({marks}) GROUP BY x.section_id ORDER BY s.ordinal", (document, *acts))]


def _named(numbers: list[str]) -> str:
    shown, rest = numbers[:NAMED], len(numbers) - NAMED
    return ", ".join(shown) + (f" og {rest} til" if rest > 0 else "")


def _day(iso: str) -> str:
    year, month, day = iso.split("-")
    return f"{day}.{month}.{year}"


def _act(href: str) -> str:
    kind, _, rest = href.partition("/")
    date, _, number = rest.rpartition("-") if rest.count("-") == 3 else (rest, "", "")
    written = _day(date) if date.count("-") == 2 else date
    return f"{'lov' if kind == 'lov' else 'forskrift'} {written}" + (f" nr. {number}" if number else "")


def atom(db: sqlite3.Connection, site_url: str, *, only_with_forms: bool = False) -> str:
    """The feed as text. ``site_url`` is where the folder is served, for example ``https://example.no``."""
    site = site_url.rstrip("/")
    with_forms = bool(db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'form_link'").fetchone())
    with_sections = bool(db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'changed_section'").fetchone())
    rows = _rows(db, with_forms, only_with_forms)
    name = "changes-with-forms.xml" if only_with_forms else "changes.xml"
    newest = rows[0]["in_force"] if rows else "1970-01-01"
    lines = [
        '<?xml version="1.0" encoding="utf-8"?>',
        '<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="nb">',
        f"  <title>{escape(TITLE_WITH_FORMS if only_with_forms else TITLE)}</title>",
        "  <subtitle>" + escape("Bygger på det Lovdatas åpne filer selv sier om siste endring. Sier ikke hva endringen gikk ut på. "
                                "Betaversjon fra et privat initiativ, ikke en offentlig tjeneste."
                                + (" Skjemaene er fra Oppgaveregisteret hos Brønnøysundregistrene." if with_forms else ""))
        + "</subtitle>",
        f"  <id>{escape(feed_site(site))}/feed/{name}</id>",
        f"  <link rel=\"self\" type=\"application/atom+xml\" href={quoteattr(f'{site}/feed/{name}')}/>",
        f"  <link rel=\"alternate\" type=\"text/html\" href={quoteattr(f'{site}/#changes')}/>",
        f"  <updated>{newest}T00:00:00Z</updated>",
        f"  <author><name>{escape(NAME)}</name></author>",
        "  <rights>" + escape("Lovdata: Norsk lisens for offentlige data (NLOD 2.0)."
                              + (" Brønnøysundregistrene, Oppgaveregisteret: åpne dokumenter fra et offentlig organ (offentleglova § 7)." if with_forms else "")) + "</rights>",
    ]
    for row in rows:
        title = (row["short_title"] or "").split(" – ")[0] or row["title"]
        # A law is changed by a law: a link filed as a regulation (a constitutional amendment announced by resolution) is not called one.
        acts = ", ".join(("vedtak ført hos Lovdata som " if row["kind"] == "law" and a.startswith("forskrift/") else "") + _act(a) for a in row["acts"])
        words = [f"{KIND.get(row['kind'], row['kind'])}. Siste endring gjelder fra {_day(row['in_force'])}, ved {acts}."]
        words.append(f"{row['referred_by_others']} henvisninger og hjemler fra andre dokumenter lander på dokumentet eller paragrafer i det."
                     if row["referred_by_others"] else "Ingen andre dokumenter viser til det i dataene våre.")
        if with_sections and row["kind"] == "law":
            changed = _changed(db, row["document_id"], row["act_ids"])
            words.append(f"Lovdatas noter nevner endringen under {len(changed)} {'paragraf' if len(changed) == 1 else 'paragrafer'}: {_named([section_head(c['number']) for c in changed])}."
                         if changed else "Ingen note under en paragraf nevner endringen; en paragraf som er opphevet helt, kan være borte fra filene.")
            on = [section_head(c["number"]) for c in changed if c["forms"]]
            if on:
                words.append(f"Skjemaer i Oppgaveregisteret oppgir {_named(on)} som lovhjemmel.")
        if with_forms:
            # "det" would point back at the section named in the sentence before; the count is for the whole document
            whole = "loven eller en paragraf i den" if row["kind"] == "law" else "forskriften eller en paragraf i den"
            words.append(f"{row['forms']} {'skjema' if row['forms'] == 1 else 'skjemaer'} i Oppgaveregisteret oppgir {whole} som lovhjemmel." if row["forms"]
                         else f"Ingen skjemaer i Oppgaveregisteret oppgir {whole} som lovhjemmel.")
        link = f"{site}/#document/{quote(row['document_id'], safe='')}"
        lines += [
            "  <entry>",
            f"    <title>{escape(title)}</title>",
            f"    <id>{escape(TAG)}:change:{escape(row['document_id'])}:{row['in_force']}:{escape('+'.join(row['acts']))}</id>",
            f"    <link rel=\"alternate\" type=\"text/html\" href={quoteattr(link)}/>",
            f"    <updated>{row['in_force']}T00:00:00Z</updated>",
            f"    <summary>{escape(' '.join(words))}</summary>",
            "  </entry>",
        ]
    lines.append("</feed>")
    return "\n".join(lines) + "\n"
