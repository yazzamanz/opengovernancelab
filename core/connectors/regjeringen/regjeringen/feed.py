"""The newest ministry consultations (høringer), from the RSS feed regjeringen.no offers to subscribers.

    https://www.regjeringen.no/no/rss/Rss/2581966/?documentType=dokumenter/høringer

One request gives the 100 newest: title, the ministry's own short text, the day it was published and the address of the
page. **The feed has no deadline**, and no ministry as a field. Nothing is guessed: a row says that the deadline is on the
page at regjeringen.no.

This one address is asked for and no other. The site refuses programs the list of consultations and the pages themselves
(HTTP 403), and this reader does not try them. A challenge page, or anything else that is not the feed, stops the run.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ElementTree
from datetime import datetime
from email.utils import parsedate_to_datetime
from typing import Any

URL = "https://www.regjeringen.no/no/rss/Rss/2581966/?documentType=dokumenter/h%C3%B8ringer"
DESCRIBES = "Innholdstype: dokumenter/høringer"   # a filter the site does not know gives an empty feed, not an error
_PAGE = re.compile(r"^(https://www\.regjeringen\.no/no/dokument(?:er)?/[^?#]*/id(\d+)/)(?:\?[^#]*)?$")


class FeedError(ValueError):
    """What came is not the feed, or a row in it could not be read."""


def _words(text: str | None) -> str | None:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", text or "")).strip() or None


def _day(text: str | None) -> str:
    try:
        found: datetime = parsedate_to_datetime(text or "")
    except (TypeError, ValueError) as error:
        raise FeedError(f"not a date: {text!r}") from error
    return found.date().isoformat()   # the feed writes Norwegian time, so this is the Norwegian day


def build(body: bytes, provenance: dict[str, Any]) -> list[dict[str, Any]]:
    """One record per consultation, newest first. The address is kept without what the feed adds to count its readers."""
    if b"<!DOCTYPE" in body[:2000] or b"<!ENTITY" in body:
        raise FeedError("the answer is a page or has a document type, not the feed")
    try:
        channel = ElementTree.fromstring(body.decode("utf-8-sig").strip()).find("channel")
    except (ElementTree.ParseError, UnicodeDecodeError) as error:
        raise FeedError(f"the answer is not a feed: {error}") from error
    if channel is None or (channel.findtext("description") or "").strip() != DESCRIBES:
        raise FeedError("the feed does not say that it is the feed of consultations")
    records = []
    for item in channel.findall("item"):
        page, title = _PAGE.match((item.findtext("link") or "").strip()), _words(item.findtext("title"))
        if page is None or title is None:
            raise FeedError(f"a row has no title or an address of another shape: {item.findtext('link')!r}")
        records.append({"type": "ministry_consultation", "id": f"regjeringen:consultation:{page.group(2)}", "page_id": page.group(2), "url": page.group(1),
                        "title": title, "summary": _words(item.findtext("description")), "published": _day(item.findtext("pubDate")), "provenance": provenance})
    if not records:
        raise FeedError("the feed has no rows")
    return sorted(records, key=lambda r: (r["published"], int(r["page_id"])), reverse=True)
