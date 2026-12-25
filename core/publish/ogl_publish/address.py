"""The portal's own address, and the one it had first.

The portal was first served at Netlify's address and moved to its own domain. The host says which address a build is for
(``URL`` on Netlify, read by ``scripts/netlify_build.sh``), so nothing changes until the domain is set as the main one there.
From the first build after that, the old address forwards every page to the same page at the new one. Previews of pull
requests have addresses of their own, which the rules do not name.
"""

from __future__ import annotations

SITE = "https://forvaltningstvilling.no"
EARLIER = "https://forvaltningstvilling.netlify.app"


def redirects(site_url: str | None) -> str | None:
    """The rules for ``_redirects``, or None when the folder is not built for the portal's own domain."""
    if (site_url or "").rstrip("/") != SITE:
        return None
    # Netlify reads the front page and the rest as two rules. "!" forwards also where the folder has a file at that path.
    host = EARLIER.removeprefix("https://")
    return "".join(f"{scheme}://{host}/ {SITE}/ 301!\n{scheme}://{host}/* {SITE}/:splat 301!\n" for scheme in ("https", "http"))


def feed_site(site: str) -> str:
    """The address in a feed's id. An id never changes, so the feeds keep the one they had before the portal moved."""
    return EARLIER if site == SITE else site
