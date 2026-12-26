"""Coming political meetings per kommune, and what its council is to decide or has just decided, from the kommuner's own sites.

Many kommuner have their calendar of meetings on their own site through Acos' website module. The page asks the kommune's own domain for
the list, and so does this. The addresses are the ones in ``core/publish/sources/kommune_sources.jsonl``. robots.txt is read first on
every site, for the page and for the list, and a no is a no. The list answers only a visitor who has opened the page, by a cookie the page
gives everyone; it is kept for that one visit. The systems that turn programs away are not asked at all.

**No private person is let through (AGENTS.md rule 3).** Agendas can name people or point to somebody's house. So a title is kept only when
it is on the agenda of a kommunestyre or formannskap, is about a subject this file knows, and has nothing that points to a person, a
property, an application or a complaint. The rest is counted and left out. That also leaves out many harmless titles, which is the price;
the link to the meeting shows them all. Who attended, and the documents, are never asked for.
"""

from __future__ import annotations

import http.cookiejar
import json
import re
import time
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit
from urllib.robotparser import RobotFileParser

from . import __version__
from .common import AGENT, SourceError

KEPT_DAYS = 1   # asked at most once a day
ADDRESSES = Path(__file__).resolve().parents[3] / "publish" / "sources" / "kommune_sources.jsonl"
LIST = "/api/presentation/v2/nye-innsyn/"
# The kommuner whose own site answered with such a list on 26 December 2026, when all 249 addresses were asked once.
READABLE = tuple("""
1106 1114 1119 1121 1124 1133 1145 1146 1149 1508 1514 1516 1520 1525 1528 1531 1578 1580 1851 1853 1857 1860 1868 1870 1871 3103 3112 3222 3407 3420
3426 3428 3439 3449 3451 3452 3453 3454 3901 3903 3905 3907 4012 4014 4602 4611 4618 4621 4626 4636 4638 4645 4647 4648 4650 5054 5057 5058 5626
""".split())
COMING = 10       # meetings kept per kommune: the first page of the list
HELD_DAYS = 60    # an older meeting is not news
AT_ONCE = 8        # sites, never two questions to one site at a time. With 16, two sites timed out
PAUSE = 0.5       # seconds between two questions to one site

COUNCIL = re.compile(r"kommunestyre|heradsstyre|bystyre|formannskap", re.I)
# Names of public bodies. "Fond" and "legat" are often named after people, and so are not taken.
BODY = re.compile(r"kommunestyre|heradsstyre|bystyre|formannskap|ut[vw]al|råd|komit[eé]|nemnd|styre", re.I)
NOT_BODY = re.compile(r"fond|legat|stiftelse|arv(?:inger)?\b|\bbo\b", re.I)
ROUTINE = re.compile(
    r"godkjenn\w* (?:av|møte|innkall|protokoll|sak)|innkalling|protokoll|referat|spørsmål|spørretime|interpellasjon|eventuelt|orientering|informasjon til|"
    r"melding om vedtak|skriv og meld|meldinger$|opprop|møteplan|møtebok|årshjul", re.I)
PRIVATE = re.compile(
    r"\b(?:gnr|bnr|gbnr|g\.?nr|snr|fnr|plan-?id|gård\w*nummer)\b|\d+\s*/\s*\d+\s*(?:/|,|-|–|og\b|$|\s[A-ZÆØÅ])|\d+-\d+/\d+|\d{6}|@|"
    r"\w+(?:vegen|veien|gata|gaten|gate|vei|veg|allé|bakken|svingen|åsen|lia|stien|haugen|tunet)\s+\d+|\b(?:vegen|veien|gate|vei|veg|plass)\s+\d+|"
    r"klag|dispensasjon|konsesjon|ferdigattest|brukstillat|tillat|søknad|søker\b|søkjar|fritak|permisjon|oppsigelse|oppseiing|ansett|tilset|tilsett|konstituer|personal|erstatning|"
    r"rettssak|søksmål|stevning|forlik|advokat|løyve|bevilling|skjenke|varsel|varsling|unntatt|unnateke|u\.?\s?off|offl|fvl|ekspropri|innløs|tvang|vergemål|"
    r"\bval(?:g)? av|suppleringsval|nyval|oppnemn|oppnevn|utpek|ordfører|ordførar|direktør|rådmann|ettergi|æres|innbyggerforslag|innbyggerinitiativ|innbyggarinitiativ|"
    r"kjøp|\bsal|tomt|privat ve[gi]|\bg[aå]rd(?:en)?\b|eiendom(?!sskatt)|eigedom(?!sskatt)|grunneier|grunneigar|frådeling|fradeling|"
    r"tilskudd til|tilskot til|støtte|garanti|lån til|minne|gave|legat|fond", re.I)
SUBJECT = re.compile(
    r"budsjett|økonomi|handlings(?:plan|program)|kommuneplan|kommunedelplan|samfunnsdel|arealdel|planstrategi|planprogram|temaplan|strategi|regnskap|rekneskap|tertial|"
    r"årsmelding|årsrapport|årsberetning|skole|skule|barnehage|sykehjem|sjukeheim|helse|omsorg|barnevern|beredskap|ros-analyse|klima|energi|avgift|gebyr|"
    r"betalingsregulativ|eiendomsskatt|eigedomsskatt|forskrift|reglement|retningslin|bosetting|busetting|busetjing|flyktning|forvaltningsrevisjon|eierskap|eigarskap|"
    r"tilstandsrapport|bolig|bustad|trafikk|vann|vatn|avløp|renovasjon|kultur|idrett|folkehelse|frivillig|integrering|digital|organisering|samarbeid|investering|kvalitet|"
    r"likestilling|anskaff|næringsplan|bibliotek|brann", re.I)
# Two words with a capital after each other, also with an initial between them, and a capital after "fra": a name of a person looks like this.
LETTER = r"[^\W\d_]"
NAME = re.compile(rf"(?=(\b{LETTER}[\w'’-]+)\s+(?:{LETTER}\.\s*)*({LETTER}[\w'’-]+))")
FROM = re.compile(rf"\b(?:fra|frå|ved|for|til|av)\s+({LETTER}[\w'’-]*)\s*(?:$|[-–,.:;(])", re.I)

Ask = Callable[[str, "bytes | None"], str]


def names_a_person(text: str) -> bool:
    """True when the text has something shaped like a person's name. Names of places and firms are caught too, and that is accepted."""
    return any(a[0].isupper() and b[0].isupper() for a, b in NAME.findall(text))


def body_of(title: str) -> str | None:
    """The name of the body that meets, or None when it is not clearly the name of a public body and nothing more."""
    name = " ".join(title.split())
    return name if len(name) <= 90 and BODY.search(name) and not NOT_BODY.search(name) and not names_a_person(name) and not re.search(r"\d{3}|@", name) else None


def shown(title: str) -> bool:
    """Whether a matter's title may be shown. When in doubt, no."""
    text = " ".join(title.split())
    lone = any(word[0].isupper() for word in FROM.findall(text))
    return len(text) <= 200 and bool(SUBJECT.search(text)) and not (ROUTINE.search(text) or PRIVATE.search(text) or names_a_person(text) or lone)


class SameSite(urllib.request.HTTPRedirectHandler):
    """Follows a redirect only on the site it came from. Another site has a robots.txt of its own, which nobody has read, so it is never asked."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(newurl).hostname != urlsplit(req.full_url).hostname:
            raise SourceError(f"the site sends the question on to {urlsplit(newurl).hostname}, which was not asked")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def visitor(page: str) -> Ask:
    """Asks one site, one question at a time, with one visitor's cookies."""
    opener = urllib.request.build_opener(SameSite, urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def ask(address: str, body: bytes | None = None) -> str:
        time.sleep(PAUSE)
        request = urllib.request.Request(address, data=body, headers={"User-Agent": AGENT, "Referer": page, **({"Content-Type": "application/json"} if body is not None else {})})
        with opener.open(request, timeout=30) as response:
            return response.read().decode("utf-8", "replace")
    return ask


def _day(text: str) -> date:
    return datetime.strptime(text, "%d.%m.%Y").date()


def _listed(item: dict[str, Any]) -> int:
    count = str(item["properties"].get("saksfremlegg") or "0")
    return int(count) if count.isdigit() else 0


def _question(*pairs: tuple[str, str]) -> bytes:
    return json.dumps({"keyValues": [{"key": k, "value": v} for k, v in pairs], "type": 1}).encode()


def _matters(answer: dict[str, Any]) -> list[str]:
    return [m["title"] for part in answer["content"]["b"] if part.get("key") == "MEETING_CASES" for m in part["b"]]


def meetings_of(code: str, page: str, today: date, ask: Ask) -> list[dict[str, Any]]:
    """The meetings of one kommune, as rows."""
    site = "https://" + (urlsplit(page).hostname or "")
    rules = RobotFileParser()
    rules.parse(ask(site + "/robots.txt", None).splitlines())
    if not (rules.can_fetch(AGENT, page) and rules.can_fetch(AGENT, site + LIST)):
        raise SourceError("robots.txt says no")
    ask(page, None)
    coming = json.loads(ask(site + LIST + "overviewInit", _question()))["content"]["searchItems"]["items"]
    held = json.loads(ask(site + LIST + "overview", _question(("Dato", today.isoformat()), ("Dato", ""), ("Dato", "HeldMeetings"))))["content"]["searchItems"]["items"]
    chosen = [("coming", i) for i in coming if _day(i["properties"]["dato"]) >= today][:COMING]
    chosen += [("held", i) for i in held if COUNCIL.search(i["title"]) and _listed(i) and today - timedelta(days=HELD_DAYS) <= _day(i["properties"]["dato"]) < today][:1]
    rows = []
    for kind, item in chosen:
        facts, body = item["properties"], body_of(item["title"])
        if not body or re.search(r"avlys", f"{item.get('status')} {facts.get('statusMelding')}", re.I):
            continue
        clock = str(facts.get("tid") or "")
        row = {"region_code": code, "kind": kind, "body": body, "held_on": _day(facts["dato"]).isoformat(), "starts_at": clock if re.fullmatch(r"\d\d:\d\d", clock) else None,
               "url": page.split("#")[0] + "#/details/" + quote(item["identifier"], safe="!-_.~"), "matters_listed": _listed(item), "matters": []}
        if _listed(item) and COUNCIL.search(body):
            titles = _matters(json.loads(ask(site + LIST + "mote/" + quote(item["identifier"], safe="!-_.~"), b"")))
            row |= {"matters_listed": len(titles), "matters": list(dict.fromkeys(" ".join(t.split()) for t in titles if shown(t)))}
        rows.append(row)
    return rows


def read(today: date | None = None, visit: Callable[[str], Ask] = visitor, codes: tuple[str, ...] = READABLE) -> dict[str, Any]:
    today = today or datetime.now(timezone.utc).date()
    pages = {line["region_code"]: line["url"] for line in map(json.loads, ADDRESSES.read_text("utf-8").splitlines()) if line["kind"] == "meetings"}

    def one(code: str) -> tuple[str, list[dict[str, Any]] | None, str]:
        try:
            return code, meetings_of(code, pages[code], today, visit(pages[code])), ""
        except (SourceError, OSError, KeyError, TypeError, ValueError, AttributeError) as error:   # one site that is down does not take the others with it
            return code, None, f"{type(error).__name__}: {error}"[:200]

    with ThreadPoolExecutor(AT_ONCE) as pool:
        answers = list(pool.map(one, codes))
    missed = {code: why for code, rows, why in answers if rows is None}
    if len(missed) * 2 > len(codes):
        raise SourceError(f"{len(missed)} of {len(codes)} kommuner could not be read, such as {next(iter(missed.items()))}")
    return {"rows": [row for _, rows, _ in answers for row in rows or []], "asked": len(codes), "answered": [code for code, rows, _ in answers if rows is not None], "missed": missed}


def document(found: dict[str, Any], retrieved_at: str) -> dict[str, Any]:
    """What is written to file. A title the filter would not let through is a failure here too, so nothing gets past by another road."""
    rows, wrong = found["rows"], []
    for row in rows:
        if row["body"] != body_of(row["body"]) or not all(shown(t) for t in row["matters"]) or (row["matters"] and not COUNCIL.search(row["body"])):
            wrong.append(f"{row['region_code']} {row['held_on']}: something that must not be shown")
        if len(row["matters"]) > row["matters_listed"]:
            wrong.append(f"{row['region_code']} {row['held_on']}: more matters than the agenda has")
    if not rows:
        wrong.append("nothing was read")
    return {
        "type": "kommune_meetings", "connector": "kommune_outlook", "connector_version": __version__, "source": "meetings", "retrieved_at": retrieved_at,
        "read_from": [str(len(found["answered"])) + " kommuner's own sites"],
        "licence": {"claimed": None, "verified": False, "evidence": "The kommuner state no licence for these lists. They are public bodies' own open content (contract, section 6).", "attribution": "Kilde: kommunenes egne møtekalendere"},
        "measures": [], "rows": sorted(rows, key=lambda r: (r["region_code"], r["kind"] == "held", r["held_on"], r["starts_at"] or "", r["body"], r["url"])),
        "notes": {k: found[k] for k in ("asked", "answered", "missed")}, "failures": wrong[:50], "ok": not wrong,
    }
