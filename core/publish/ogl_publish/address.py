"""The portal's name, its address and its repository, read from ``address.json`` beside this file (issue #1629).

A copy of the portal changes that file. It has ``name``, ``address`` and ``repository``, and ``earlier_address`` only where the portal has moved:
without it nothing is forwarded and a feed's id has the address itself.

The portal was first served at Netlify's address and moved to its own domain. The host says which address a build is for
(``URL`` on Netlify, read by ``scripts/netlify_build.sh``), so nothing changes until the domain is set as the main one there.
From the first build after that, the old address forwards every page to the same page at the new one, but not ``/api/``. Previews of pull
requests have addresses of their own, which the rules do not name.
"""

from __future__ import annotations

import json
from pathlib import Path

_FILE = json.loads(Path(__file__).with_name("address.json").read_text("utf-8"))
NAME: str = _FILE["name"]
SITE: str = _FILE["address"].rstrip("/")
REPOSITORY: str = _FILE["repository"].rstrip("/")
EARLIER: str | None = _FILE.get("earlier_address")


def redirects(site_url: str | None) -> str | None:
    """The rules for ``_redirects``, or None when the folder is not built for the portal's own domain."""
    if not EARLIER or (site_url or "").rstrip("/") != SITE:
        return None
    # The first rule that matches counts. /api/* comes first and is not forwarded (issue #735): it is rewritten to itself on
    # the old address (200), so the function there answers. A 301 turns a POST into a GET, and after any forward, a 308
    # too, the page's request would go to another origin, which the function does not allow.
    # Netlify reads the front page and the rest as two rules. "!" applies a rule also where something answers at that path.
    host = EARLIER.removeprefix("https://")
    return "".join(f"{scheme}://{host}/api/* /api/:splat 200!\n{scheme}://{host}/ {SITE}/ 301!\n{scheme}://{host}/* {SITE}/:splat 301!\n"
                   for scheme in ("https", "http"))


def feed_site(site: str) -> str:
    """The address in a feed's id. An id never changes, so the feeds keep the one they had before the portal moved."""
    return EARLIER if EARLIER and site == SITE else site
