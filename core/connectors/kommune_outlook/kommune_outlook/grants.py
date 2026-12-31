"""Money a kommune can apply for, for the choices on floods, slides and climate (issue #636).

Each scheme is read from the publisher's own page. What the page says of the scheme, of the money and of the deadline is held here word for
word, and **a scheme is given out only when all of it still stands on the page**. A scheme whose page has new words is left out and named in
the notes: an old deadline does more harm than none. Which schemes are here, and which topic they stand under, is this project's choice.

A deadline is either one day (``ends_on``), after which the pages leave the scheme out, or the same day every year (``yearly``, MM-DD).
"""

from __future__ import annotations

import html
import re
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Any
from urllib.parse import urlsplit

from . import __version__
from .common import SourceError, http_bytes

KEPT_DAYS = 7
WAIT = {"www.nve.no": 20}   # seconds between two questions, as the site's robots.txt asks
NVE = "Norges vassdrags- og energidirektorat (NVE)"
_NVE = "https://www.nve.no/naturfare/oekonomiske-stoetteordninger-til-kartlegging-og-sikring-mot-naturfare/"
_SHARE = ("NVE kan dekke inntil 90 % av kostnadene ved et tiltak.", "Kommunen er ansvarlig for å dekke de resterende 10 %, distriktsandelen.")
_JULY = "Søknadsfrist er 1. juli hvert år."


@dataclass(frozen=True)
class Grant:
    id: str
    topic: str                      # a topic of ogl_ontology.groups.topics
    title: str                      # the page's own heading
    publisher: str
    url: str
    says: str                       # what one can apply for, word for word
    money: tuple[str, ...]          # what it covers and what the kommune pays, word for word
    deadline: str                   # word for word
    ends_on: str | None = None      # YYYY-MM-DD, for a deadline that comes once
    yearly: str | None = None       # MM-DD, for one that comes every year


GRANTS = (
    Grant("nve-kartlegging-flom", "brann-og-beredskap", "Tilskudd til kartlegging av flomfare", NVE, _NVE + "tilskudd-til-kartlegging-av-flomfare/",
          "Det kan søkes om tilskudd til å kartlegge faresoner for flom langs vassdrag der det i dag finnes eksisterende bebyggelse.",
          ("Kommunen får dekket reelle, dokumenterte kostnader opp til det innvilgede beløpet.",
           "Kommunen må dekke kostnader knyttet til administrasjon og oppfølging av kartleggingsprosjektet."), _JULY, yearly="07-01"),
    Grant("nve-utredning-sikring", "brann-og-beredskap", "Utredning og planlegging av fysiske sikringstiltak", NVE, _NVE + "utredning-og-planlegging-av-fysiske-sikringstiltak/",
          "Kommuner kan søke NVE om økonomisk støtte (tilskudd) til utredning og planlegging av sikringstiltak for områder med bebyggelse hvor man har identifisert og kartlagt faresoner for flom eller skred.",
          _SHARE, _JULY, yearly="07-01"),
    Grant("nve-nye-sikringstiltak", "brann-og-beredskap", "Gjennomføring av nye fysiske sikringstiltak", NVE, _NVE + "gjennomfoering-av-nye-fysiske-sikringstiltak/",
          "Kommuner kan søke NVE om økonomisk støtte (tilskudd) til bygging/gjennomføring av sikringstiltak for områder med bebyggelse hvor man har identifisert og kartlagt faresoner.",
          _SHARE, _JULY, yearly="07-01"),
    Grant("nve-riving-flytting", "brann-og-beredskap", "Riving og flytting av fareutsatt bebyggelse med personopphold", NVE, _NVE + "riving-og-flytting-av-fareutsatt-bebyggelse-med-personopphold/",
          "Dersom kostnadene ved sikring vil være urimelig høye i forhold til verdien av bebyggelse som sikres, kan det i særlige tilfeller gis tilskudd til riving og flytting av fareutsatt boligbebyggelse.",
          _SHARE, _JULY, yearly="07-01"),
    Grant("miljodirektoratet-klima-og-natursats", "klima-og-natur", "Kommuner kan søke støtte til å jobbe med klima og natur", "Miljødirektoratet",
          "https://www.miljodirektoratet.no/aktuelt/fagmeldinger/2026/november-2026/kommuner-kan-soke-stotte-til-a-jobbe-med-klima-og-natur/",
          "En ny støtteordning gir kommuner og fylkeskommuner mulighet til å gjennomføre helhetlige tiltak for klima og natur.",
          ("Dette er midler som skal betales ut over tre år.",), "Fristen for å søke er 15. februar 2027.", ends_on="2027-02-15"),
)


def words_of(page: str) -> str:
    """The words a reader sees on a page, with one space between them and none before a full stop or a comma."""
    text = html.unescape(re.sub(r"(?s)<(script|style)\b.*?</\1>|<!--.*?-->|<[^>]+>", " ", page))
    return re.sub(r" (?=[.,;:])", "", " ".join(text.split()))


def read(get: Callable[[str], bytes] = http_bytes, wait: Callable[[float], None] = time.sleep) -> dict[str, Any]:
    rows, missed, asked = [], {}, set()
    for grant in GRANTS:
        host = urlsplit(grant.url).hostname or ""
        if host in asked:
            wait(WAIT.get(host, 1))
        asked.add(host)
        try:
            text = words_of(get(grant.url).decode("utf-8", "replace"))
        except (SourceError, OSError) as error:   # one page that is down does not take the others with it
            missed[grant.id] = f"{type(error).__name__}: {error}"[:200]
            continue
        gone = [q for q in (grant.title, grant.says, *grant.money, grant.deadline) if q not in text]
        if gone:
            missed[grant.id] = "no longer on the page: " + " | ".join(gone)
        else:
            rows.append({**asdict(grant), "money": list(grant.money)})
    if not rows:
        raise SourceError(f"no scheme could be read, such as {next(iter(missed.items()))}")
    return {"rows": rows, "missed": missed}


def document(found: dict[str, Any], retrieved_at: str) -> dict[str, Any]:
    wrong = [f"{r['id']}: needs one deadline, a day or a day every year" for r in found["rows"] if (r["ends_on"] is None) == (r["yearly"] is None)]
    return {
        "type": "kommune_grants", "connector": "kommune_outlook", "connector_version": __version__, "source": "grants", "retrieved_at": retrieved_at,
        "read_from": [g.url for g in GRANTS],
        "licence": {"claimed": None, "verified": False, "evidence": "No licence is stated on the pages. They are public bodies' own open content (contract, section 6).",
                    "attribution": "Kilde: NVE og Miljødirektoratet, sidene om tilskudd til kommuner"},
        "measures": [], "rows": found["rows"], "notes": {"missed": found["missed"]}, "failures": wrong, "ok": not wrong,
    }
