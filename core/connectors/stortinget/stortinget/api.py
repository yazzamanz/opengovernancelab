"""Addresses, dates and code lists of data.stortinget.no."""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any

from public_services.http import RedirectRefused, same_site_opener

from . import __version__

BASE = "https://data.stortinget.no/eksport"
TERMS_URL = "https://data.stortinget.no/om-datatjenesten/bruksvilkar/"
OPEN = same_site_opener()  # a redirect to another host is not read as Stortinget's answer (issue #524)
CALLS_PER_MINUTE = 100  # the limit the terms state

# The JSON answer gives these as numbers. The names are the ones the XML answer gives for the same cases
# (compared for session 2026-2027 on 2026-12-19).
CASE_TYPES = {1: "budsjett", 2: "alminneligsak", 3: "lovsak"}
# 6 is from session 2013-2014, where the XML answer has one case "bortfalt" and the JSON answer one case with 6
# (compared on 2026-12-19; issue #102).
CASE_STATUSES = {1: "behandlet", 2: "til_behandling", 3: "mottatt", 5: "trukket", 6: "bortfalt"}
DOCUMENT_GROUPS = {0: "ikke_spesifisert", 1: "proposisjon", 2: "melding", 3: "redegjorelse", 4: "representantforslag",
                   5: "grunnlovsforslag", 6: "dokumentserien", 7: "innstillingssaker", 8: "innberetning"}

_SESSION_RE = re.compile(r"^(\d{4})-(\d{4})$")
_DATE_RE = re.compile(r"^/Date\((-?\d+)([+-])(\d{2})(\d{2})\)/$")

Get = Callable[[str], bytes]


class SourceError(RuntimeError):
    pass


def check_session(session: str) -> str:
    match = _SESSION_RE.match(session)
    if not match or int(match.group(2)) != int(match.group(1)) + 1:
        raise ValueError(f"a session is written like 2026-2027, got {session!r}")
    return session


def url(name: str, **parameters: str) -> str:
    """``saker`` and ``stortingsvedtak`` take ``sesjonid``. JSON is asked for explicitly."""
    return f"{BASE}/{name}?{urllib.parse.urlencode({**parameters, 'format': 'json'})}"


def http_get(address: str, attempts: int = 3, timeout: float = 120.0) -> bytes:
    request = urllib.request.Request(address, headers={"User-Agent": f"opengovernancelab-stortinget/{__version__}"})
    last = "no attempt made"
    for attempt in range(attempts):
        try:
            with OPEN(request, timeout) as response:
                return response.read()
        except RedirectRefused as error:
            raise SourceError(str(error)) from error
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            last = f"{type(error).__name__}: {error}"
            if attempt + 1 < attempts:
                time.sleep(2 * (attempt + 1))
    raise SourceError(f"gave up on {address} after {attempts} attempts; last problem: {last}")


def read(body: bytes, list_key: str) -> list[dict[str, Any]]:
    """The list in one answer. The service starts its JSON with a byte order mark."""
    try:
        payload = json.loads(body.decode("utf-8-sig"))
        rows = payload[list_key]
    except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError) as error:
        raise SourceError(f"the answer has no readable {list_key}: {type(error).__name__}: {error}") from error
    if not isinstance(rows, list):
        raise SourceError(f"{list_key} is not a list")
    return rows


def parse_date(value: str | None) -> str | None:
    """``/Date(1791237600000+0200)/`` as an ISO time with the offset the source gives."""
    if not value:
        return None
    match = _DATE_RE.match(value)
    if not match:
        raise ValueError(f"not a date from Stortinget: {value!r}")
    offset = timedelta(hours=int(match.group(3)), minutes=int(match.group(4)))
    zone = timezone(offset if match.group(2) == "+" else -offset)
    return (datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(milliseconds=int(match.group(1)))).astimezone(zone).isoformat()
