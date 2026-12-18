"""Builders for the non-legal ids in the shared data contract (issue #4).

``service_id`` is the form the public-service connector already emits.
``region_id``, ``budget_id`` and ``kostra_id`` have no emitter yet: the contract
lists them as provisional, and the forms here are the proposal for the
connectors in issues #5, #10 and #13 to use. Changing them later is cheap only
while nothing emits them.
"""

from __future__ import annotations

import re
import urllib.parse
from collections.abc import Mapping

_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
_TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


class InvalidId(ValueError):
    """A part does not fit the id form."""


def _digits(value: int | str, width: int, name: str) -> str:
    text = str(value).strip()
    if not text.isdigit() or len(text) > width:
        raise InvalidId(f"{name} must be at most {width} digits: {value!r}")
    return text.zfill(width)


def _is_url(value: str) -> bool:
    return value.startswith(("http://", "https://", "urn:"))


def service_id(
    service_uri: str,
    identifier: str | None = None,
    *,
    source: str,
    host_sources: Mapping[str, str] | None = None,
) -> str:
    """``service:{source}:{local}``, the record id of a public service.

    ``local`` is ``identifier`` when that is not itself a URL, otherwise the last
    segment of the URI. ``host_sources`` maps a URI host to a source key
    (``platform.altinn.no`` → ``altinn``); any other host gets ``source``.
    """
    host = urllib.parse.urlsplit(service_uri).netloc
    key = (host_sources or {}).get(host, source)
    if identifier and not _is_url(identifier):
        local = identifier
    else:
        tail = service_uri.rstrip("/#")
        local = tail.rsplit("#", 1)[-1] if "#" in tail else tail.rsplit("/", 1)[-1]
    if not local:
        raise InvalidId(f"no local identifier in service URI: {service_uri!r}")
    return f"service:{key}:{local}"


def region_id(klass: int | str, code: str, valid_from: str) -> str:
    """``region:{klass}:{code}@{valid_from}`` (issue #5).

    ``klass`` is the SSB Klass classification number (131 kommune, 104 fylke,
    127 fylkeskommune, 103 bydel). ``code`` is kept as the string Klass gives,
    so a leading zero is never lost. ``valid_from`` is ``YYYY-MM-DD``.
    """
    klass_text = str(klass).strip()
    if not klass_text.isdigit():
        raise InvalidId(f"klass must be a Klass classification number: {klass!r}")
    if not isinstance(code, str) or not code.isdigit():
        raise InvalidId(f"region code must be a string of digits: {code!r}")
    if not _DATE_RE.fullmatch(valid_from):
        raise InvalidId(f"valid_from must be YYYY-MM-DD: {valid_from!r}")
    return f"region:{int(klass_text)}:{code}@{valid_from}"


def budget_id(year: int | str, kapittel: int | str, post: int | str | None = None) -> str:
    """State budget line: ``budget:state:{year}:{kapittel}`` or ``…:{kapittel}:{post}``.

    Kapittel is four digits and post two, the two halves of DFØ's six-digit
    ``Post_id``. Proposed form; no connector emits it yet.
    """
    year_text = str(year).strip()
    if not re.fullmatch(r"\d{4}", year_text):
        raise InvalidId(f"year must be four digits: {year!r}")
    base = f"budget:state:{year_text}:{_digits(kapittel, 4, 'kapittel')}"
    return base if post is None else f"{base}:{_digits(post, 2, 'post')}"


def budget_id_from_post_id(year: int | str, post_id: int | str) -> str:
    """The same id from DFØ's six-digit ``Post_id`` (kapittel + post)."""
    text = str(post_id).strip()
    if not re.fullmatch(r"\d{6}", text):
        raise InvalidId(f"Post_id must be exactly six digits: {post_id!r}")
    return budget_id(year, text[:4], text[4:])


KOSTRA_KINDS = ("funksjon", "art")


def kostra_id(kind: str, code: str) -> str:
    """KOSTRA concept: ``kostra:{kind}:{code}`` with kind ``funksjon`` or ``art``.

    ``code`` is kept as SSB writes it. Proposed form; no connector emits it yet.
    """
    if kind not in KOSTRA_KINDS:
        raise InvalidId(f"kind must be one of {KOSTRA_KINDS}: {kind!r}")
    if not isinstance(code, str) or not _TOKEN_RE.fullmatch(code):
        raise InvalidId(f"not a KOSTRA code: {code!r}")
    return f"kostra:{kind}:{code}"
