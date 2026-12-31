"""Changes on their way for every kommune that no decided law shows yet: proposals, matters sent back and reviews under way (issue #636).

The portal already lists what has been decided. This is what comes before that, and it is read from the page of the body that says it. As in
``grants``, the words are held here word for word, and **an item is given out only when all of them still stand on the page**. Such news grows
old, and the page that told it stays as it was. So each item has a day (``read_again``) after which it is left out until somebody has read what
became of it. The headings are plain names of the
subject. How far it has come is told by the publisher's own sentences.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Any
from urllib.parse import urlsplit

from . import __version__
from .common import SourceError, http_bytes
from .grants import words_of

KEPT_DAYS = 7
WAIT = {"www.stortinget.no": 5}   # seconds between two questions, as the site's robots.txt asks


@dataclass(frozen=True)
class Item:
    id: str
    topic: str               # a topic of ogl_ontology.groups.topics
    title: str               # the name of the subject, nothing more
    publisher: str
    url: str
    says: tuple[str, ...]    # word for word
    said_on: str             # YYYY-MM-DD
    read_again: str          # YYYY-MM-DD: after this day it is not shown before somebody has read what became of it


ITEMS = (
    Item("tilfluktssteder", "brann-og-beredskap", "Tilfluktssteder", "Sivilforsvaret, på nettsiden til DSB",
         "https://www.dsb.no/aktuelt/tilsvar-kommunene-skal-fa-hjelp-med-a-sikre-gode-dekningsrom/",
         ("Regjeringen har sendt forslag til nytt regelverk om tilfluktssteder på høring.",
          "Forslaget innebærer at utsatte kommuner skal kartlegge eksisterende kapasitet og tilstand og utarbeide planer for hvordan befolkningen kan sikres tilfredsstillende beskyttelse i tilfluktssteder."),
         "2026-08-20", "2027-06-30"),
    Item("reservestrom-mobilnett", "brann-og-beredskap", "Reservestrøm i mobilnettet", "Nasjonal kommunikasjonsmyndighet (Nkom)",
         "https://nkom.no/aktuelt/vurderer-nye-krav-til-reservestrom-i-mobilnettet--risikobildet-har-endret-seg",
         ("Dagens krav er minst to timer reservestrøm i større tettsteder og i gjennomsnitt fire timer i resten av landet.",
          "Den endelige rapporten skal etter planen legges frem innen mars 2027."), "2026-05-08", "2027-03-31"),
    Item("overvannsgebyr", "vann-og-avfall", "Gebyr for overvann", "Stortinget",
         "https://www.stortinget.no/no/Saker-og-publikasjoner/Publikasjoner/Referater/Stortinget/2026-2027/refs-202627-12-03/?all=true",
         ("Stortinget sender Prop. 83 L (2025–2026) tilbake til regjeringen og ber om at den samlede gebyrbelastningen for de berørte av vann- og avløpsgebyrer og et overvannsgebyr utredes nærmere "
          "før saken eventuelt fremmes på nytt.",), "2026-12-03", "2027-06-30"),
    Item("avlopsdirektiv", "vann-og-avfall", "EUs reviderte avløpsdirektiv", "Klima- og miljødepartementet, i svar til Stortinget",
         "https://www.stortinget.no/no/Saker-og-publikasjoner/Sporsmal/Skriftlige-sporsmal-og-svar/Skriftlig-sporsmal/?qnid=131484",
         ("Klima- og miljødepartementet jobber med å innlemme det reviderte avløpsdirektivet i EØS-avtalen, og med å forberede gjennomføring av direktivet i norsk rett.",
          "Direktivet har strengere krav og omfatter flere tettbebyggelser sammenlignet med det opprinnelige avløpsdirektivet fra 1991."), "2026-12-03", "2027-06-30"),
)


def read(get: Callable[[str], bytes] = http_bytes, wait: Callable[[float], None] = time.sleep) -> dict[str, Any]:
    rows, missed, asked = [], {}, set()
    for item in ITEMS:
        host = urlsplit(item.url).hostname or ""
        if host in asked:
            wait(WAIT.get(host, 1))
        asked.add(host)
        try:
            text = words_of(get(item.url).decode("utf-8", "replace"))
        except (SourceError, OSError) as error:   # one page that is down does not take the others with it
            missed[item.id] = f"{type(error).__name__}: {error}"[:200]
            continue
        gone = [q for q in item.says if q not in text]
        if gone:
            missed[item.id] = "no longer on the page: " + " | ".join(gone)
        else:
            rows.append({**asdict(item), "says": list(item.says)})
    if not rows:
        raise SourceError(f"nothing could be read, such as {next(iter(missed.items()))}")
    return {"rows": rows, "missed": missed}


def document(found: dict[str, Any], retrieved_at: str) -> dict[str, Any]:
    wrong = [f"{r['id']}: says nothing, or is to be read again before it was said" for r in found["rows"] if not r["says"] or r["read_again"] <= r["said_on"]]
    return {
        "type": "kommune_ahead", "connector": "kommune_outlook", "connector_version": __version__, "source": "ahead", "retrieved_at": retrieved_at,
        "read_from": [i.url for i in ITEMS],
        "licence": {"claimed": None, "verified": False, "evidence": "No licence is stated on the pages. They are public bodies' own open content (contract, section 6).",
                    "attribution": "Kilde: Stortinget, DSB og Nkom, sidene om endringer på vei"},
        "measures": [], "rows": found["rows"], "notes": {"missed": found["missed"]}, "failures": wrong, "ok": not wrong,
    }
