"""HTTP GET with retries, for the network sources.

One failed call must not stop a run that takes half an hour, and a broken
answer must not pass as data. So every call:

* retries on 429, 5xx, connection errors, timeouts and unreadable JSON,
  waiting longer each time (and honouring ``Retry-After``);
* gives up with a clear error after the last attempt;
* never retries other 4xx answers, which mean the request itself is wrong.
"""

from __future__ import annotations

import json
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable

from . import __version__

RETRY_STATUS = frozenset({429, 500, 502, 503, 504})


class SourceError(RuntimeError):
    """The source could not be read, or answered with something that is not data."""


class NotFound(SourceError):
    """The source answered 404 for this address."""


@dataclass(frozen=True)
class HttpConfig:
    timeout: float = 120.0  # seconds per attempt
    retries: int = 4  # extra attempts after the first
    backoff: float = 2.0  # first wait in seconds; doubles each time
    max_wait: float = 60.0


Opener = Callable[[urllib.request.Request, float], Any]


def _default_opener(request: urllib.request.Request, timeout: float) -> Any:
    return urllib.request.urlopen(request, timeout=timeout)


def get_json(
    url: str,
    accept: str = "application/json",
    config: HttpConfig = HttpConfig(),
    opener: Opener = _default_opener,
    sleep: Callable[[float], None] = time.sleep,
) -> Any:
    """Fetch ``url`` and return the parsed JSON body."""
    request = urllib.request.Request(
        url,
        headers={"Accept": accept, "User-Agent": f"opengovernancelab-public-services/{__version__}"},
    )
    last = "no attempt made"
    for attempt in range(config.retries + 1):
        wait = min(config.backoff * (2**attempt), config.max_wait)
        try:
            with opener(request, config.timeout) as response:
                status = getattr(response, "status", 200)
                if status != 200:
                    raise SourceError(f"unexpected HTTP status {status} from {url}")
                body = response.read()
            try:
                return json.loads(body)
            except (ValueError, UnicodeDecodeError) as error:
                last = f"answer is not JSON ({error})"
        except urllib.error.HTTPError as error:
            if error.code == 404:
                raise NotFound(f"HTTP 404 from {url}") from error
            if error.code not in RETRY_STATUS:
                raise SourceError(f"HTTP {error.code} from {url}") from error
            last = f"HTTP {error.code}"
            retry_after = error.headers.get("Retry-After") if error.headers else None
            if retry_after and retry_after.isdigit():
                wait = min(float(retry_after), config.max_wait)
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError) as error:
            last = f"{type(error).__name__}: {error}"
        if attempt < config.retries:
            sleep(wait)
    raise SourceError(f"gave up on {url} after {config.retries + 1} attempts; last problem: {last}")
