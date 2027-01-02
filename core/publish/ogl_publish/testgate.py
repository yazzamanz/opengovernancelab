"""The page with the countdown and the code, in front of the portal before it opens to everyone. Off unless ``site/velkommen/settings.json`` says ``"on": true``.

The code slows a visitor down and hides nothing: the repository and the data are public, and the check runs in the reader's own browser. It is therefore in the two
pages a person opens and nowhere else. ``les/``, ``data/``, ``feed/``, ``demo/``, ``llms.txt`` and ``/api/`` answer as before, for AI assistants, scripts and the next build.

- ``GATE`` stands first in the head of ``index.html`` and of the pages of ``/tvilling/``. Only the browser knows what stands after ``#``, so it is the browser that
  remembers where a link led and goes there once the code is right. With the switch off not one sign of it is in the pages.
- It holds only at the addresses in ``hosts``, so a deploy preview and a build on someone's own machine are open, and not for a browser a program drives
  (``navigator.webdriver``), so the live checks go on. It ends by itself when ``opens`` is past.
- ``?kode=CODE`` before the ``#`` of any address at the portal is the code in a link.
- ``/velkommen/`` is always written. With the switch off it only sends the reader on, so an address copied in the test period does not die with it.

    python -m ogl_publish.testgate "THE CODE"     # the line for settings.json; capitals, spaces and hyphens do not matter
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

FOLDER = "velkommen"
KEY = "lovgraf.testkode"  # named in the privacy statement (site/portal/src/privacy.js, KEPT)
OPEN_VIEWS = ("personvern", "feedback", "tilgjengelighet")  # what everyone must be able to read, or to tell us, without a code
HEAD = re.compile(r'<meta charset="utf-8"(?: /)?>\n')
DAYS = ("mandag", "tirsdag", "onsdag", "torsdag", "fredag", "lørdag", "søndag")
MONTHS = ("januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember")
# A page of these opens without a code, and only it: the next page the reader goes to from there asks.
GATE = """<script>
(() => {
  const gate = __GATE__;
  if (!gate.hosts.includes(location.hostname) || Date.now() >= gate.opens) return;
  window.testPeriod = true;
  const here = new URL(location.href), code = here.searchParams.get("kode");
  here.searchParams.delete("kode");
  let known = navigator.webdriver;
  try { known = known || localStorage.getItem(gate.key) === gate.code; } catch { /* the browser keeps nothing */ }
  if (known) { if (code !== null) history.replaceState(history.state, "", here); return; }
  const look = () => {
    if (code || location.pathname.includes("/tvilling/") || !gate.open.includes(location.hash.slice(1).split("/")[0])) {
      document.documentElement.style.visibility = "hidden";
      location.replace("/velkommen/#" + new URLSearchParams({ til: location.pathname + here.search + location.hash, ...(code ? { kode: code } : {}) }));
    }
  };
  look(); addEventListener("hashchange", look);
})();
</script>
"""


class TestGateError(ValueError):
    """The settings cannot be used, so nothing is published."""

    __test__ = False  # not a test, whatever its name begins with


def code_hash(code: str) -> str:
    """The same for "Blå bil 7", "BLÅ-BIL-7" and "blåbil7". The script in page.html does the same."""
    plain = re.sub(r"[^0-9A-ZÆØÅ]", "", code.upper())
    if not plain:
        raise TestGateError("the code has no letter or digit")
    return hashlib.sha256(plain.encode("utf-8")).hexdigest()


def settings(folder: Path) -> dict[str, Any]:
    """``settings.json``, checked: a switch that is half set must not close the portal."""
    given = json.loads((folder / "settings.json").read_text("utf-8"))
    if set(given) != {"on", "opens", "code_sha256", "hosts"} or not isinstance(given["on"], bool):
        raise TestGateError("settings.json must have on (true or false), opens, code_sha256 and hosts, and nothing else")
    opens = datetime.fromisoformat(given["opens"])
    if opens.tzinfo is None:
        raise TestGateError("opens must say the time zone, such as 2027-01-19T09:00:00+01:00")
    if not re.fullmatch(r"[0-9a-f]{64}", given["code_sha256"]):
        raise TestGateError("code_sha256 is not one: run python -m ogl_publish.testgate CODE")
    if not isinstance(given["hosts"], list) or not given["hosts"]:
        raise TestGateError("hosts must name the addresses the code is asked for at")
    return {**given, "opens": opens}


def when(opens: datetime) -> str:
    """"tirsdag 19. januar 2027 kl. 09.00", in Norwegian time."""
    at = opens.astimezone(ZoneInfo("Europe/Oslo"))
    return f"{DAYS[at.weekday()]} {at.day}. {MONTHS[at.month - 1]} {at.year} kl. {at:%H.%M}"


def write(out: Path, folder: Path) -> bool:
    """Writes ``velkommen/index.html`` and, with the switch on, puts the gate in the pages that are in ``out``. Says whether the switch is on."""
    chosen = settings(folder)
    told = {"on": chosen["on"], "opens": int(chosen["opens"].timestamp() * 1000), "code": chosen["code_sha256"] if chosen["on"] else "", "key": KEY}
    page = (folder / ("page.html" if chosen["on"] else "on.html")).read_text("utf-8")
    page = page.replace("__GATE__", json.dumps(told)).replace("__WHEN__", html.escape(when(chosen["opens"])))
    (out / FOLDER).mkdir(exist_ok=True)
    (out / FOLDER / "index.html").write_text(page, "utf-8")
    if not chosen["on"]:
        return False
    gate = GATE.replace("__GATE__", json.dumps({**told, "hosts": chosen["hosts"], "open": OPEN_VIEWS}))
    for name in ("index.html", "tvilling/index.html", "tvilling/en.html"):
        path = out / name
        if not path.is_file():
            continue
        text = path.read_text("utf-8")
        if len(HEAD.findall(text)) != 1:
            raise TestGateError(f"{name} has no single place in its head for the code")
        path.write_text(HEAD.sub(lambda found: found[0] + gate, text), "utf-8")
    return True


if __name__ == "__main__":
    print(f'"code_sha256": "{code_hash(" ".join(sys.argv[1:]))}"')
