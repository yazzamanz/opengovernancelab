"""One way to ask a source: a name that says who asks, a few tries, and an error with the address in it."""

from __future__ import annotations

import http.client
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Mapping

from . import __version__

TRIES = 4
AGENT = f"opengovernancelab-hazard-map/{__version__}"


class SourceError(RuntimeError):
    pass


def fetch(address: str, data: Mapping[str, Any] | bytes | None = None, headers: Mapping[str, str] | None = None, timeout: float = 120.0,
          sleep: Callable[[float], None] = time.sleep) -> bytes:
    body = data if isinstance(data, bytes) or data is None else urllib.parse.urlencode(data).encode()
    request = urllib.request.Request(address, data=body, headers={"User-Agent": AGENT, **(headers or {})})
    for left in reversed(range(TRIES)):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as answer:
                return answer.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as error:
            code = getattr(error, "code", None)
            if not left or (code is not None and 400 <= code < 500 and code != 429):
                raise SourceError(f"{address[:200]} could not be read: {type(error).__name__}: {error}") from error
            sleep(2.0 * (TRIES - left) * (5 if code == 429 else 1))
    raise AssertionError("not reached")


def save(address: str, file: Path, timeout: float = 120.0, sleep: Callable[[float], None] = time.sleep, until: float = math.inf) -> None:
    """Fetch a file that is too large to hold in memory. One that breaks off is fetched again from the start. Nothing is fetched after ``until`` (``time.time()``)."""
    request = urllib.request.Request(address, headers={"User-Agent": AGENT})
    for left in reversed(range(TRIES)):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as answer, file.open("wb") as out:
                while block := answer.read(1 << 20):
                    if time.time() > until:
                        raise SourceError(f"{address[:200]} had not come when the time was up")
                    out.write(block)
                whole = answer.headers.get("Content-Length")
            if whole is not None and file.stat().st_size != int(whole):
                raise ConnectionError(f"{file.stat().st_size} of {whole} bytes came")
            return
        except (urllib.error.URLError, http.client.HTTPException, OSError) as error:
            code = getattr(error, "code", None)
            if not left or (code is not None and 400 <= code < 500 and code != 429):
                raise SourceError(f"{address[:200]} could not be read: {type(error).__name__}: {error}") from error
            sleep(10.0 * (TRIES - left))


def fetch_json(address: str, data: Mapping[str, Any] | None = None, **more: Any) -> Any:
    body = fetch(address, data, **more)
    try:
        return json.loads(body)
    except ValueError as error:
        raise SourceError(f"{address[:200]} did not answer with JSON") from error


def kept(cache: Path | None, name: str, get: Callable[[], bytes]) -> bytes:
    """What an earlier run in the same folder fetched, or a new answer. For work on the program; the weekly job has no cache."""
    if cache is None:
        return get()
    file = cache / name
    if not file.is_file():
        file.parent.mkdir(parents=True, exist_ok=True)
        part = file.with_name(file.name + ".part")
        part.write_bytes(get())
        part.rename(file)
    return file.read_bytes()
