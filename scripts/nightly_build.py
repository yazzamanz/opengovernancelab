#!/usr/bin/env python3
"""Starts one build of the portal on Netlify and waits until it is published (issue #611).

    NETLIFY_BUILD_HOOK=... python3 scripts/nightly_build.py

Netlify's list of deploys is public for this site, so no key is needed to see how it went. Exit code 0 when a production
build that began after the call is published, 1 when it failed, did not come or the hook is not set up. The hook's address is
never printed.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
import time
import urllib.request

DEPLOYS = "https://api.netlify.com/api/v1/sites/forvaltningstvilling.netlify.app/deploys?per_page=50"
WAIT_MINUTES = 60


def newest_since(deploys: list[dict], start: dt.datetime) -> dict | None:
    """The first production deploy made at or after ``start``: the one the call began, or a merge at the same time."""
    made = [d for d in deploys if d["context"] == "production" and dt.datetime.fromisoformat(d["created_at"].replace("Z", "+00:00")) >= start]
    return min(made, key=lambda d: d["created_at"]) if made else None


def read_deploys() -> list[dict]:
    with urllib.request.urlopen(DEPLOYS, timeout=60) as answer:
        return json.load(answer)


def main(read=read_deploys, call=urllib.request.urlopen, pause=time.sleep, now=lambda: dt.datetime.now(dt.timezone.utc)) -> int:
    hook = os.environ.get("NETLIFY_BUILD_HOOK", "").strip()
    if not hook.startswith("https://api.netlify.com/build_hooks/"):
        print("::error::The secret NETLIFY_BUILD_HOOK is not set, or is not the address of a Netlify build hook. No build was started.")
        return 1
    start = now() - dt.timedelta(seconds=30)  # the two clocks may differ a little
    try:
        call(urllib.request.Request(hook + "?trigger_title=Nightly+build", data=b"{}", method="POST"), timeout=60).close()
    except Exception as error:  # the error's own words could hold the address
        print(f"::error::Netlify did not take the call ({type(error).__name__}). No build was started.")
        return 1
    print("Netlify was asked for a build")
    seen = None
    for _ in range(WAIT_MINUTES):
        pause(60)
        try:
            seen = newest_since(read(), start)
        except (OSError, ValueError) as error:
            print(f"Netlify's list could not be read this time ({type(error).__name__})")
            continue
        if seen and seen["state"] == "ready" and seen.get("published_at"):
            print(f"published {seen['published_at']}, deploy {seen['id']}")
            return 0
        if seen and seen["state"] == "error":
            print(f"::error::The nightly build failed. The portal stands as it was. See {seen['admin_url']}/deploys/{seen['id']}")
            return 1
    print("::error::" + (f"The nightly build was not done after {WAIT_MINUTES} minutes (state {seen['state']})." if seen else "No build began after the call."))
    return 1


if __name__ == "__main__":
    sys.exit(main())
