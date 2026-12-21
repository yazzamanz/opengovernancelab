"""One consultation page on regjeringen.no: its case reference, what it links to, and how many answered.

Two addresses are asked for a consultation, and no others:

* the page itself, ``…/id3048094/``
* its list of responses, ``…/id3048094/?showSvar=true``, and ``…?showSvar=true&page=2`` and on when the list is
  longer than one page.

regjeringen.no's robots.txt disallows the address of a single response (``?uid=…``) and the filter parameters.
``allowed`` holds every request to the two shapes above; anything else is refused before it is sent.

**What is not kept.** The list of responses names who answered, and some are private persons. Only the number
of responses in each of the source's own sender categories is kept. No name of a sender, no address of a
response and no text of a response is read into a record, a manifest or a log. The list of bodies invited to
answer is counted, not kept.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from bs4 import BeautifulSoup

HOST = "https://www.regjeringen.no"
PAGE_SIZE = 100  # responses per page of the list
MAX_PAGES = 200
# Every consultation in the index lies under /no/dokumenter/. Nothing else on the site is asked for.
_PAGE_RE = re.compile(r"^https://www\.regjeringen\.no/no/dokumenter/[^?#]*/id(\d+)/$")
_LIST_RE = re.compile(r"^https://www\.regjeringen\.no/no/dokumenter/[^?#]*/id(\d+)/\?showSvar=true(?:&page=([1-9]\d{0,3}))?$")
_REFERENCE_RE = re.compile(r"(\d{2,4}/\d{1,6})(?:\s*[-–]\s*\d+)?")
_HITS_RE = re.compile(r"(\d+)\s+treff")
SECTIONS = ("horingsresultat", "horingsbrev", "horingsnotater", "horingsinstanser", "horingssvar")
CHALLENGE_MARKS = ("Just a moment", "cf-challenge", "challenge-platform", "Attention Required")


class NotAllowed(ValueError):
    pass


class Challenge(RuntimeError):
    """The site answered with a page that asks the client to prove it is a browser."""


def allowed(address: str) -> str:
    """The address, when it is one of the two shapes this reader may ask for. Otherwise ``NotAllowed``."""
    if _PAGE_RE.match(address) or _LIST_RE.match(address):
        return address
    raise NotAllowed(f"not an address this reader may request: {address}")


def allowed_page(address: str) -> str:
    """The address, when it is a consultation's own page. A list of responses is refused here."""
    if _PAGE_RE.match(address):
        return address
    raise NotAllowed(f"not the page of a consultation: {address}")


def list_address(page_address: str, page: int = 1) -> str:
    return allowed(page_address + "?showSvar=true" + (f"&page={page}" if page > 1 else ""))


def is_challenge(markup: str) -> bool:
    return any(mark in markup[:20000] for mark in CHALLENGE_MARKS)


def _clean(text: str | None) -> str | None:
    return re.sub(r"\s+", " ", text).strip() or None if text else None


def _links(element: Any) -> list[dict[str, str | None]]:
    out = []
    for link in element.find_all("a") if element is not None else []:
        href = link.get("href") or ""
        if not href or "showSvar" in href or "?uid=" in href:
            continue
        out.append({"href": HOST + href if href.startswith("/") else href, "text": _clean(link.get_text())})
    return out


def read_page(markup: str) -> dict[str, Any] | None:
    """What a consultation page says about itself, or None when the page is not laid out as a consultation."""
    soup = BeautifulSoup(markup, "html.parser")
    status_box = soup.select_one(".horing-meta")
    if soup.select_one(".page-horing") is None or status_box is None:
        return None
    meta = {tag.get("name"): tag.get("content") for tag in soup.find_all("meta") if (tag.get("name") or "").startswith("DC.")}
    subjects = [tag.get("content") for tag in soup.find_all("meta") if tag.get("name") == "DC.Subject" and tag.get("content")]
    reference = soup.select_one(".horing-ref")
    reference_text = _clean(reference.get_text()) if reference else None
    number = _REFERENCE_RE.search(reference_text or "")
    sections = {name: soup.find(id=name) for name in SECTIONS}
    boxes = {name: (element.parent if element is not None else None) for name, element in sections.items()}
    invited = boxes["horingsinstanser"]
    return {
        "title": meta.get("DC.Title"), "ministry_on_the_page": meta.get("DC.Creator"), "date_on_the_page": meta.get("DC.Date"),
        "subjects": subjects, "status_box_as_written": _clean(status_box.get_text(" ")),
        "case_reference_as_written": reference_text,
        # The number is unique inside one ministry only, so it is kept together with the ministry.
        "ministry_case": {"ministry": meta.get("DC.Creator"), "number": number.group(1)} if number else None,
        "sections": [name for name in SECTIONS if sections[name] is not None],
        "result_links": _links(boxes["horingsresultat"]),
        "paper_links": _links(boxes["horingsbrev"]) + _links(boxes["horingsnotater"]),
        "invited_lines": len(invited.find_all(["p", "li"])) if invited is not None else None,
        "has_a_list_of_responses": sections["horingssvar"] is not None,
    }


def read_list(markup: str) -> dict[str, Any] | None:
    """Sender categories on one page of a list of responses, and the total the page states. No name is read."""
    soup = BeautifulSoup(markup, "html.parser")
    if soup.select_one(".page-horing") is None:
        return None
    stated = soup.select_one("p.count")
    hits = _HITS_RE.search(stated.get_text()) if stated else None
    items = soup.select("[data-horingssvar-list] li")
    return {"stated_total": int(hits.group(1)) if hits else None,
            "categories": [(item.get("data-instans") or "").strip() or "no_category_given" for item in items]}


def count_responses(pages: list[dict[str, Any]]) -> dict[str, Any]:
    categories: Counter[str] = Counter()
    for page in pages:
        categories.update(page["categories"])
    stated = next((page["stated_total"] for page in pages if page["stated_total"] is not None), None)
    counted = sum(categories.values())
    return {"responses_counted": counted, "responses_stated_by_the_page": stated,
            "counted_equals_stated": (counted == stated) if stated is not None else None,
            "responses_by_sender_category": dict(sorted(categories.items())), "list_pages_read": len(pages)}
