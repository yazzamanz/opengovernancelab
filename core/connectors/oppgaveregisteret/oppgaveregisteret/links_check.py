"""Which of the web addresses in the register no longer lead anywhere.

The register gives a web address for most forms, and many of them are old: the body has moved its pages and the register
still has the address from before. ``check`` asks each address once, one at a time per host with a pause between, and keeps
those that answer 404 (not found) or 410 (gone). Every other answer is left alone: a page that asks for a login, refuses a
program or does not answer in time is not a dead page.

The result is a dated measurement, kept in ``data/not_found.json`` beside this file, so that a build does not ask several
hundred pages and does not change from night to night. An address the register has since corrected is not in the list, and
its new address is shown at once. Make it again with ``python -m oppgaveregisteret check-links``.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from collections import defaultdict
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, urlsplit

KEPT = Path(__file__).parent / "data" / "not_found.json"
GONE = (404, 410)
PAUSE = 0.5
NEVER_ASKED = ("lovdata.no",)  # the project makes no automated request to Lovdata's pages


def whole(address: str) -> str:
    """The address with its scheme. The register writes some as ``www.altinn.no``, which a browser reads as a page of this site."""
    address = address.strip()
    return address if "://" in address else "https://" + address


def ask(address: str) -> int | None:
    """The status the address answers with, after redirects; None when there is no answer."""
    request = urllib.request.Request(quote(address, safe="%/:=&?~#+!$,;'@()*[]"), headers={"User-Agent": "Mozilla/5.0 (compatible; opengovernancelab-linkcheck)"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except (OSError, ValueError):
        return None


def check(addresses: Iterable[str], checked_on: str, get: Callable[[str], int | None] = ask, pause: float = PAUSE) -> dict:
    by_host: dict[str, list[str]] = defaultdict(list)
    for address in sorted({whole(a) for a in addresses}):
        by_host[(urlsplit(address).hostname or "").lower()].append(address)

    def one_host(host: str) -> list[tuple[str, int | None]]:
        if any(host == h or host.endswith("." + h) for h in NEVER_ASKED):
            return []
        answers = []
        for address in by_host[host]:
            answers.append((address, get(address)))
            time.sleep(pause)
        return answers

    with ThreadPoolExecutor(16) as pool:
        answers = [a for host in pool.map(one_host, by_host) for a in host]
    return {"checked_on": checked_on, "addresses_asked": len(answers), "not_found": sorted(a for a, status in answers if status in GONE)}


def kept(path: Path = KEPT) -> dict:
    return json.loads(path.read_text("utf-8"))
