"""HTTP GET with retries, for the network sources.

One failed call must not stop a run that takes half an hour, and a broken
answer must not pass as data. So every call:

* retries on 429, 5xx, connection errors, timeouts, an answer cut off
  halfway (``http.client.IncompleteRead``) and unreadable JSON,
  waiting longer each time (and honouring ``Retry-After``);
* gives up with a clear error after the last attempt;
* never retries other 4xx answers, which mean the request itself is wrong;
* follows a redirect only on the same host (issue #524).

``read`` is the same for any page or file, and is what the connectors that are asked in every build use: at most two more tries,
with longer waits, and a redirect is followed only on the same site (issues #432 and #519).
"""

from __future__ import annotations

import email.utils
import http.client
import json
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Callable

from . import __version__

RETRY_STATUS = frozenset({429, 500, 502, 503, 504})
WAITS = (15.0, 60.0)  # seconds before a page is asked for again, the first time and the second
NOT_BETTER_LATER = frozenset({501, 505})  # the server says that it cannot do what is asked for: asking again does not help
ONCE_MORE_WAIT = 15.0  # seconds before the one more try after a status in ``once_more``
LONGEST_WAIT = 120.0  # a source that asks us to wait longer than this is not asked again in the same run


class SourceError(RuntimeError):
    """The source could not be read, or answered with something that is not data."""


class NotFound(SourceError):
    """The source answered 404 for this address."""


class Refused(SourceError):
    """The source answered 401 or 403: it does not want to be asked. It is never asked again for that."""


class NoAnswer(SourceError):
    """The source did not answer, or answered with an error of its own (429, 5xx), each time it was asked."""


class RedirectRefused(SourceError):
    """The answer sends us to another site. What stands there is not the source's, so it is not read."""


class _SameSite(urllib.request.HTTPRedirectHandler):
    """Follows a redirect only over https and to the same host, or to a host under ``site`` when one is given."""

    def __init__(self, site: str | None = None) -> None:
        self.site = site

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        to, host = urllib.parse.urlsplit(newurl), urllib.parse.urlsplit(req.full_url).hostname
        same = to.hostname == host or self.site is not None and (to.hostname == self.site or (to.hostname or "").endswith("." + self.site))
        if to.scheme != "https" or not same or to.port not in (None, 443):
            fp.close()
            raise RedirectRefused(f"{req.full_url} was not fetched (redirect to {to.scheme}://{to.hostname})")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


@dataclass(frozen=True)
class HttpConfig:
    timeout: float = 120.0  # seconds per attempt
    retries: int = 4  # extra attempts after the first
    backoff: float = 2.0  # first wait in seconds; doubles each time
    max_wait: float = 60.0


Opener = Callable[[urllib.request.Request, float], Any]


def _default_opener(request: urllib.request.Request, timeout: float) -> Any:
    return same_site_opener()(request, timeout)


def get_json(
    url: str,
    accept: str = "application/json",
    config: HttpConfig = HttpConfig(),
    opener: Opener = _default_opener,
    sleep: Callable[[float], None] = time.sleep,
    once_more: frozenset[int] = frozenset(),
) -> Any:
    """Fetch ``url`` and return the parsed JSON body. An answer in ``once_more`` is asked for one more time and no more: it is for a
    source that at times answers so to a request that is right (issue #547)."""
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
            if error.code in once_more:
                once_more = once_more - {error.code}
                last = f"HTTP {error.code} from {url}"
                if attempt < config.retries:
                    sleep(ONCE_MORE_WAIT)
                    continue
            if error.code not in RETRY_STATUS:
                raise (Refused if error.code in (401, 403) else SourceError)(f"HTTP {error.code} from {url}") from error
            last = f"HTTP {error.code}"
            retry_after = error.headers.get("Retry-After") if error.headers else None
            if retry_after and retry_after.isdigit():
                wait = min(float(retry_after), config.max_wait)
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, http.client.HTTPException) as error:
            last = f"{type(error).__name__}: {error}"
        if attempt < config.retries:
            sleep(wait)
    raise SourceError(f"gave up on {url} after {config.retries + 1} attempts; last problem: {last}")


def same_site_opener(site: str | None = None, *handlers: urllib.request.BaseHandler) -> Opener:
    """Opens an address, and refuses a redirect to another site."""
    opener = urllib.request.build_opener(_SameSite(site), *handlers)
    return lambda request, timeout: opener.open(request, timeout=timeout)


def _asked_to_wait(headers: Any) -> float:
    """The seconds ``Retry-After`` asks for, given as a number or as a time; 0 when it says nothing that can be read."""
    said = (headers.get("Retry-After") or "").strip() if headers else ""
    if said.isdigit():
        return float(said)
    try:
        return max(0.0, email.utils.parsedate_to_datetime(said).timestamp() - time.time())
    except (TypeError, ValueError):
        return 0.0


def read(
    url: str,
    agent: str,
    accept: str | None = None,
    timeout: float = 60.0,
    site: str | None = None,
    waits: Sequence[float] = WAITS,
    opener: Opener | None = None,
    sleep: Callable[[float], None] | None = None,
) -> tuple[int, bytes]:
    """Status and body of ``url``. An answer other than 200 has an empty body, and it is for the caller to say what it means.

    Asks again, after each of ``waits``, only when there was no answer or the source answered 429 or 5xx (but not 501 or 505); then ``NoAnswer``. A
    refusal (401, 403) and every other answer is given back at once and never asked for again.
    """
    request = urllib.request.Request(url, headers={"User-Agent": agent, **({"Accept": accept} if accept else {})})
    opener, sleep = opener or same_site_opener(site), sleep or time.sleep
    tries, last = 0, ""
    for wait in (*waits, None):
        tries, asked = tries + 1, 0.0
        try:
            with opener(request, timeout) as response:
                return getattr(response, "status", 200), response.read()
        except urllib.error.HTTPError as error:
            error.close()
            if error.code != 429 and error.code < 500 or error.code in NOT_BETTER_LATER:
                return error.code, b""
            last, asked = f"HTTP {error.code}", _asked_to_wait(error.headers)
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException) as error:
            last = f"{type(error).__name__}: {error}"
        if wait is None:
            break
        if asked > LONGEST_WAIT:
            last += f", and it asks us to wait {asked:.0f} seconds"
            break
        sleep(max(wait, asked))
    raise NoAnswer(f"{url} gave no answer in {tries} {'try' if tries == 1 else 'tries'}; the last problem: {last}")
