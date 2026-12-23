"""The newest ministry consultations (høringer), from the RSS feed regjeringen.no offers to subscribers.

    https://www.regjeringen.no/no/rss/Rss/2581966/?documentType=dokumenter/høringer

One request gives the 100 newest: title, the ministry's own short text, the day it was published and the address of the
page. **The feed has no deadline**, and no ministry as a field. Nothing is guessed: a row says that the deadline is on the
page at regjeringen.no.

**robots.txt is read first, in every run** (``closed_by``). The feed is asked for only when robots.txt answered 200 and no
rule in it closes the address. A refusal, a challenge page, a redirect or any other doubt means that the feed is not asked
for. The rules are compared without regard to case: robots.txt names the parameter ``documenttype``, the feed's is
``documentType``, and a difference in one letter's case is not a permission.

These two addresses are asked for and no others. The site refuses programs the list of consultations and the pages themselves
(HTTP 403), and this reader does not try them. A challenge page, or anything else that is not the feed, stops the run.
"""

from __future__ import annotations

import re
import urllib.parse
import xml.etree.ElementTree as ElementTree
from datetime import datetime
from email.utils import parsedate_to_datetime
from typing import Any

ROBOTS = "https://www.regjeringen.no/robots.txt"
URL = "https://www.regjeringen.no/no/rss/Rss/2581966/?documentType=dokumenter/h%C3%B8ringer"
DESCRIBES = "Innholdstype: dokumenter/høringer"   # a filter the site does not know gives an empty feed, not an error
_PAGE = re.compile(r"^(https://www\.regjeringen\.no/no/dokument(?:er)?/[^?#]*/id(\d+)/)(?:\?[^#]*)?$")


class FeedError(ValueError):
    """What came is not the feed, or a row in it could not be read."""


def closed_by(status: int | None, body: bytes, agent: str, address: str = URL) -> str | None:
    """Why the address may not be asked for, by what robots.txt answered. None only when it was read and closes nothing here.

    Stricter than RFC 9309, since a doubt is a no: case does not count, an ``Allow`` does not open what a ``Disallow`` closes, and
    the rules for every program and those for this one both count."""
    if status != 200:
        return f"robots.txt was not given (HTTP {status})" if status else "robots.txt did not answer"
    try:
        text = body.decode("utf-8-sig")
    except UnicodeDecodeError:
        return "robots.txt could not be read as text"
    if text.lstrip().startswith("<"):
        return "a page came in place of robots.txt"
    named: list[str] = []
    in_names, for_us = False, False
    closed: list[str] = []
    for line in text.splitlines():
        key, colon, value = line.split("#", 1)[0].partition(":")
        key, value = key.strip().lower(), value.strip()
        if not colon:
            continue
        if key == "user-agent":
            named = [*named, value.lower()] if in_names else [value.lower()]
            in_names = True
            for_us = for_us or value == "*"
        elif key in ("allow", "disallow"):
            in_names = False
            if key == "disallow" and value and any(name == "*" or (name and name in agent.lower()) for name in named):
                closed.append(value)
    if not for_us:
        return "robots.txt has no rules for every program, so it may not be the whole file"
    parts = urllib.parse.urlsplit(address)
    path = urllib.parse.unquote(parts.path + ("?" + parts.query if parts.query else "")).lower()
    for value in closed:
        rule = urllib.parse.unquote(value).lower()
        pattern = ".*".join(re.escape(part) for part in rule.removesuffix("$").split("*")) + ("$" if rule.endswith("$") else "")
        if re.match(pattern, path, re.DOTALL):
            return f"robots.txt closes the address: Disallow: {value}"
    return None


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
