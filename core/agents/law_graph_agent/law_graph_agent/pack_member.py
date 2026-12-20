"""Read one file of a Lovdata pack into its graph. A function of its own so that several processes can run it."""

from __future__ import annotations

import re
from typing import Any

from .errors import InputError
from .parser import parse_law_html

_LANG_RE = re.compile(r"<html[^>]*\blang=[\"']([a-zA-Z-]+)[\"']")


def parse_member(item: tuple[str, str]) -> tuple[str, str | None, dict[str, Any] | None, str | None]:
    """(name, language, graph, None), or (name, None, None, reason) when the parser found nothing to build a document from."""
    name, html = item
    try:
        graph = parse_law_html(html, source=name, validate=False)
    except InputError as error:
        return name, None, None, str(error)
    language = _LANG_RE.search(html[:2000])
    return name, language.group(1).lower() if language else None, graph, None
