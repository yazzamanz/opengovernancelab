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

What it is not: a notice of what the change said (the packs hold the law as it stands), or of which section changed.
"""

from __future__ import annotations

import sqlite3
from typing import Any
from urllib.parse import quote
from xml.sax.saxutils import escape, quoteattr

ENTRIES = 200
# A tag URI (RFC 4151) for entry ids: this project's repository on GitHub and the day the feed was first made.
TAG = "tag:github.com,2026-12-20:yazzamanz/opengovernancelab"
TITLE = "Lovgraf Norge: sist endrede lover og forskrifter"
TITLE_WITH_FORMS = "Lovgraf Norge: endrede lover og forskrifter som skjemaer hviler på"
KIND = {"law": "Lov", "forskrift": "Forskrift"}


def _rows(db: sqlite3.Connection, with_forms: bool, only_with_forms: bool) -> list[dict[str, Any]]:
    """One row per document and day: the acts of one change are gathered, as the header names them together."""
    forms = ('(SELECT COUNT(DISTINCT form_id) FROM "form_link" WHERE to_document_id = c.document_id)' if with_forms else "NULL")
    found = db.execute(
        f'SELECT c.document_id, c.in_force, c.act_href, c.ordinal, d.kind, d.title, d.short_title, d.referred_by_others, {forms} AS forms '
        'FROM "document_change" AS c JOIN "document" AS d ON d.id = c.document_id WHERE c.in_force IS NOT NULL '
        "ORDER BY c.in_force DESC, c.document_id, c.ordinal").fetchall()
    entries: dict[tuple[str, str], dict[str, Any]] = {}
    for row in found:
        entry = entries.setdefault((row["document_id"], row["in_force"]), {**dict(row), "acts": []})
        entry["acts"].append(row["act_href"])
    kept = [e for e in entries.values() if not only_with_forms or e["forms"]]
    return kept[:ENTRIES]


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
    rows = _rows(db, with_forms, only_with_forms)
    name = "changes-with-forms.xml" if only_with_forms else "changes.xml"
    newest = rows[0]["in_force"] if rows else "1970-01-01"
    lines = [
        '<?xml version="1.0" encoding="utf-8"?>',
        '<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="nb">',
        f"  <title>{escape(TITLE_WITH_FORMS if only_with_forms else TITLE)}</title>",
        "  <subtitle>" + escape("Bygger på det Lovdatas åpne filer selv sier om siste endring. Sier ikke hva endringen gikk ut på. "
                                "Betaversjon fra et privat initiativ, ikke en offentlig tjeneste."
                                + (" Skjemaene er fra Oppgaveregisteret; lisensen for de dataene er ikke bekreftet av Brønnøysundregistrene." if with_forms else ""))
        + "</subtitle>",
        f"  <id>{escape(site)}/feed/{name}</id>",
        f"  <link rel=\"self\" type=\"application/atom+xml\" href={quoteattr(f'{site}/feed/{name}')}/>",
        f"  <link rel=\"alternate\" type=\"text/html\" href={quoteattr(f'{site}/#changes')}/>",
        f"  <updated>{newest}T00:00:00Z</updated>",
        "  <author><name>Lovgraf Norge</name></author>",
        "  <rights>" + escape("Lovdata: Norsk lisens for offentlige data (NLOD 2.0)."
                              + (" Brønnøysundregistrene, Oppgaveregisteret: lisens ikke bekreftet av utgiveren." if with_forms else "")) + "</rights>",
    ]
    for row in rows:
        title = (row["short_title"] or "").split(" – ")[0] or row["title"]
        acts = ", ".join(_act(a) for a in row["acts"])
        words = [f"{KIND.get(row['kind'], row['kind'])}. Siste endring gjelder fra {_day(row['in_force'])}, ved {acts}."]
        words.append(f"{row['referred_by_others']} henvisninger og hjemler fra andre dokumenter lander på dokumentet eller paragrafer i det."
                     if row["referred_by_others"] else "Ingen andre dokumenter viser til det i datagrunnlaget.")
        if with_forms:
            words.append(f"{row['forms']} {'skjema' if row['forms'] == 1 else 'skjemaer'} i Oppgaveregisteret oppgir det som lovhjemmel (lisens ikke bekreftet)." if row["forms"]
                         else "Ingen skjemaer i Oppgaveregisteret oppgir det som lovhjemmel.")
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
