#!/usr/bin/env python3
"""Does every outside link on the portal open what it points to? (issue #424)

    python scripts/link_status.py check LINKS --out FOLDER [--site URL] [--before FILE] [--minutes N] [--only TEXT]
    python scripts/link_status.py read --out FOLDER [--address URL]

**check** is run by the workflow ``link-status``, once a week. **read** is run by ``scripts/netlify_build.sh``, and by the
workflow for its ``--before``: it fetches the file the workflow keeps, checks that it is whole, leaves out every answer older
than ``OLD_DAYS``, and asks no site for anything.

LINKS is ``data/outside_links.json`` from a folder ``ogl_publish export`` wrote, or from the site that is live: every outside
address but those the project made at Lovdata, with the places that carry it. That file names the parts the list is in (issue #1049). They are read from the folder
``outside_links`` beside it, and when there is none, from the site in ``--site`` or in the environment's ``SITE``, which the workflow
sets. A part that is missing or is another than the file names stops the check. Each address is asked once, and two files are written in FOLDER:

    link_status.jsonl   one record per address: what answered, when it was asked, and which pages carry it
    link_status.json    the day, the counts, and the checksum of the first file

**What is asked.** HEAD first. A file that answers (a PDF, a spreadsheet) is settled by that. A page is then read with GET,
since many sites answer 200 with a page that says it does not exist, and so is an address where HEAD got another answer than yes.
A site that answers 401, 403 or 429 is not asked again for that address, and after a 429 it gets the longest pause. A 405 or 406
to GET is asked once more with ``Accept: */*``. Once a host has
needed GET, its other addresses are asked with GET at once, but for those that end as a file does: one request and not two. At most
``MOST_READ`` bytes are read, and nothing of the page is kept but its title.

**How it is asked.** One request at a time per host with a pause between, also when redirects lead to the same host from
several links, with a name that says who asks. robots.txt is asked first and obeyed (RFC 9309), with its Crawl-delay.
An address that did not answer is tried once more after all the others.

**How long it takes.** Most sites are done in an hour. A site with many links and a long Crawl-delay is not: Stortinget asks for
five seconds and has thousands. So no new address is asked after ``--minutes``. ``--before`` is the file from the last check:
addresses it does not have are asked first, then those asked longest ago, and an address that is not reached keeps its record
from before, with its own day. One that has never been reached has no record.

**What is never asked.** lovdata.no (AGENTS.md rule 2), also when another address redirects there. The list has the addresses
at Lovdata that a form, a register or a text gives, but not those the project makes for each section (issue #505); each is only
held against the forms Lovdata uses and against the documents in the export, and ``why`` says what it found. regjeringen.no is
not asked either: rule 2 leaves it to the connector.

**The verdicts** (the same words as QA's checker):

    ok          it answered, and the page does not say that it is missing
    dead        404 or 410, and nothing else: the only verdict that takes a link away from the reader
    moved_home  it leads to the front page of a site: the page itself is not there
    unclear     another 4xx, or an answer of 200 from a page that seems to say it is missing or not available: a person must look
    error       no answer, or 5xx
    refused     401, 403 or 429, robots.txt, or a certificate this program cannot verify: a person must look
    skipped     never asked, see above

A page of skjema.no is the same for every form, also for one that is not there, so for those the site is asked one thing more:
what its own script asks first.

A verdict says what one request saw on one day. It does not say that a page or a form is withdrawn.

Exit codes: 0 the check was made, however many links are dead. 1 the checker itself failed: no links in the list, or
more than half of the addresses gave no answer, which says more of the network here than of the sites. Nothing is written then.
Exit codes of read: 0 the file is there, or there is none yet (it says so); 1 it could not be fetched or is not whole.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import html
import http.client
import http.cookiejar
import ipaddress
import json
import os
import re
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from collections import defaultdict
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core" / "publish"))

from ogl_publish.outsidelinks import Link, has_lovdata_form, host_of, is_under, read  # noqa: E402

AGENT = "opengovernancelab-linkcheck"
USER_AGENT = f"{AGENT}/1.0 (+https://github.com/yazzamanz/opengovernancelab)"
PAUSE_SECONDS = 1.0
SLOWER_SITES = {"data.ssb.no": 2.1}  # seconds: SSB's open API takes 30 requests a minute (issue #582)
LONGEST_DELAY = 30.0  # a Crawl-delay above this is held to this; the check would not end otherwise
TIMEOUT_SECONDS = 25.0
HOSTS_AT_ONCE = 16
MINUTES = 180.0
SECOND_ROUND_MINUTES = 20.0  # on top, for those that did not answer
MOST_READ = 300_000
MOST_REDIRECTS = 10
VERDICTS = ("ok", "dead", "moved_home", "unclear", "error", "refused", "skipped")

# --- which addresses may be asked ----------------------------------------------------------------------------------------

_BARE = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}(?:[/?#]\S*)?", re.IGNORECASE)


def whole(address: str) -> str:
    """The address with https:// where the source left it out ("www.altinn.no"). The portal's page does the same."""
    return "https://" + address if _BARE.fullmatch(address) else address


def why_never(url: str) -> str | None:
    """Why this address is not to be asked for, or None. Held for each address before it is asked, redirects too."""
    try:
        parts = urllib.parse.urlsplit(url)
        host = host_of(url)
        _ = parts.port
    except ValueError:
        return "not a web address"
    if parts.scheme.lower() not in ("http", "https") or not host:
        return "not a web address"
    if is_under(host, "lovdata.no"):
        return "lovdata.no is not asked by a program; the address " + ("has a form Lovdata uses" if has_lovdata_form(url) else "does not have a form Lovdata uses")
    if is_under(host, "regjeringen.no"):
        return "regjeringen.no is not asked by this program"
    try:
        inside = not ipaddress.ip_address(host).is_global
    except ValueError:
        inside = host == "localhost" or "." not in host
    return "not an address on the open web" if inside else None


class Rules:
    """robots.txt for one site, read by RFC 9309: the longest rule that matches decides, with * and $, and Allow wins a tie.

    ``urllib.robotparser`` takes the first rule that matches and does not know *, so it would ask for pages a site disallows."""

    def __init__(self, text: str, agent: str = AGENT) -> None:
        groups: dict[str, dict[str, Any]] = {}
        named: list[str] = []
        reading_names = False
        for line in text.removeprefix("\ufeff").splitlines():   # a byte order mark first would hide the first rule, often the one that closes the site
            key, colon, value = line.split("#", 1)[0].partition(":")
            key, value = key.strip().lower(), value.strip()
            if not colon:
                continue
            if key == "user-agent":
                named = [*named, value.lower()] if reading_names else [value.lower()]
                reading_names = True
                groups.setdefault(value.lower(), {"rules": [], "delay": 0.0})
                continue
            if key in ("allow", "disallow"):
                reading_names = False
                for name in named:
                    if value:
                        groups[name]["rules"].append((len(value), key == "allow", self._pattern(value)))
            elif key == "crawl-delay":
                reading_names = False
                if re.fullmatch(r"\d+(\.\d+)?", value):
                    for name in named:
                        groups[name]["delay"] = float(value)
        group = groups.get(agent.lower()) or groups.get("*") or {"rules": [], "delay": 0.0}
        self.rules, self.delay = group["rules"], min(group["delay"], LONGEST_DELAY)

    @staticmethod
    def _pattern(value: str) -> re.Pattern[str]:
        end = value.endswith("$")
        return re.compile(".*".join(re.escape(urllib.parse.unquote(part)) for part in value.removesuffix("$").split("*")) + ("$" if end else ""), re.DOTALL)

    def allows(self, url: str) -> bool:
        parts = urllib.parse.urlsplit(url)
        path = urllib.parse.unquote((parts.path or "/") + ("?" + parts.query if parts.query else ""))
        matching = [(length, allow) for length, allow, pattern in self.rules if pattern.match(path)]
        return max(matching)[1] if matching else True


# --- asking ----------------------------------------------------------------------------------------------------------


@dataclass
class Reply:
    status: int
    headers: Mapping[str, str]  # the names in small letters
    body: bytes = b""


class NoAnswer(RuntimeError):
    """Nothing came back: no such host, no connection, or nothing in time."""


class NotVerified(NoAnswer):
    """The site's certificate could not be verified. A browser may know more certificates than this program does."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None  # each step of a redirect is looked at before it is asked for


def _sendable(url: str) -> str:
    """The address as it goes over the wire: letters outside ASCII and spaces encoded, what is encoded already left alone."""
    parts = urllib.parse.urlsplit(url)
    host = parts.netloc.encode("idna").decode("ascii") if not parts.netloc.isascii() else parts.netloc
    safe = "/%:=&?~#+!$,;'@()*[]"
    return urllib.parse.urlunsplit((parts.scheme, host, urllib.parse.quote(parts.path, safe=safe) or "/", urllib.parse.quote(parts.query, safe=safe), ""))


_FILE = re.compile(r"\.(?:pdf|docx?|xlsx?|xlsm|pptx?|odt|ods|rtf|zip|csv|xml|json)$", re.IGNORECASE)
ACCEPT = "text/html,application/xhtml+xml,*/*;q=0.5"
REFUSED = (401, 403, 429)
Send = Callable[..., Reply]  # as ``send``


def send(method: str, url: str, cookies: http.cookiejar.CookieJar, accept: str = ACCEPT) -> Reply:
    """One request. Cookies are kept for one link only: some sites send a client that has none round in a ring."""
    opener = urllib.request.build_opener(_NoRedirect, urllib.request.HTTPCookieProcessor(cookies))
    try:
        request = urllib.request.Request(_sendable(url), method=method, headers={
            "User-Agent": USER_AGENT, "Accept": accept, "Accept-Language": "nb,no;q=0.9,en;q=0.5"})
        try:
            answer = opener.open(request, timeout=TIMEOUT_SECONDS)
        except urllib.error.HTTPError as error:
            answer = error  # an answer like any other, with a status and a page
        with answer:
            return Reply(answer.status, {k.lower(): v for k, v in answer.headers.items()}, answer.read(MOST_READ) if method == "GET" else b"")
    except (OSError, http.client.HTTPException, ValueError) as error:
        reason = getattr(error, "reason", error)
        words = f"{type(reason).__name__}: {reason}"[:200]
        raise (NotVerified if isinstance(reason, ssl.SSLCertVerificationError) else NoAnswer)(words) from error


@dataclass
class _Host:
    lock: threading.Lock = field(default_factory=threading.Lock)
    free_at: float = 0.0
    delay: float = 0.0


class Asker:
    """Asks for addresses, one at a time per host, and never one ``why_never`` or robots.txt closes."""

    def __init__(self, sender: Send = send, pause: float = PAUSE_SECONDS, sleep: Callable[[float], None] = time.sleep,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.sender, self.pause, self.sleep, self.clock = sender, pause, sleep, clock
        self.hosts: dict[str, _Host] = defaultdict(_Host)
        self.rules: dict[str, Rules | str] = {}  # by site: the rules, or why they could not be read
        self.guard = threading.Lock()
        self.needs_get: set[str] = set()  # the hosts where HEAD has not settled an address

    def ask(self, method: str, url: str, cookies: http.cookiejar.CookieJar, **more: str) -> Reply:
        name = host_of(url)
        with self.guard:
            host = self.hosts[name]
        with host.lock:
            if (wait := host.free_at - self.clock()) > 0:
                self.sleep(wait)
            try:
                reply = self.sender(method, url, cookies, **more)
                if reply.status == 429:
                    host.delay = LONGEST_DELAY  # it asks us to slow down
                return reply
            finally:
                host.free_at = self.clock() + max(self.pause, host.delay, SLOWER_SITES.get(name, 0.0))

    def first_method(self, url: str) -> str:
        return "GET" if host_of(url) in self.needs_get and not _FILE.search(urllib.parse.urlsplit(url).path) else "HEAD"

    def rules_of(self, url: str) -> Rules | str:
        """The site's rules, asked for once. A site with none (4xx) has no rule; one that cannot say (5xx) is not asked."""
        parts = urllib.parse.urlsplit(url)
        site = f"{parts.scheme.lower()}://{parts.netloc.lower()}"
        with self.guard:
            known = self.rules.get(site)
        if known is not None:
            return known
        address, found = site + "/robots.txt", None
        try:
            for _ in range(MOST_REDIRECTS):
                reply = self.ask("GET", address, http.cookiejar.CookieJar())
                target = _target(address, reply)
                if target is None:
                    found = Rules(reply.body.decode("utf-8", "replace") if reply.status == 200 else "") if reply.status < 500 else f"robots.txt answered {reply.status}"
                    break
                if why_never(target):
                    break
                address = target
        except NotVerified:
            raise
        except NoAnswer as error:
            return f"no answer: {error}"  # not kept: the second round asks again
        found = found if found is not None else Rules("")
        with self.guard:
            self.rules[site] = found
            if isinstance(found, Rules):
                self.hosts[host_of(site)].delay = max(self.hosts[host_of(site)].delay, found.delay)
        return found


def _target(url: str, reply: Reply) -> str | None:
    """Where a redirect leads, or None when the answer is not one."""
    location = reply.headers.get("location")
    if reply.status not in (301, 302, 303, 307, 308) or not location:
        return None
    try:  # headers come as Latin-1; many sites send UTF-8 in them
        location = location.encode("latin-1").decode("utf-8")
    except UnicodeError:
        pass
    return urllib.parse.urldefrag(urllib.parse.urljoin(url, location.strip()))[0]


# --- what the answer says ------------------------------------------------------------------------------------------------

_MISSING = re.compile(r"page (?:you are looking for )?(?:does not|doesn.t) exist|page not found|siden (?:finnes|eksisterer) ikke|fant ikke siden|"
                      r"finner ikke siden|(?:beklager,? )(?:vi )?fant ikke|404 ?[-–|:] |\b404\b.{0,40}(?:ikke funnet|not found)|"
                      r"siden du (?:leter etter|ser etter|prøvde å nå) (?:finnes|eksisterer) ikke|kan ikke finne siden|denne siden f(?:ant|inner) vi ikke|"
                      r"\bside(?:n)? ikke funnet|skjemaet finnes ikke|kan ikke finne skjemaet", re.IGNORECASE)
# Some sites answer 200 after sending the reader to a page that is there for this alone: ".../ugyldigskjema.aspx".
_MISSING_PLACE = re.compile(r"/(?:404|not-?found|page-?not-?found|ikke-?funnet|ugyldig-?skjema)(?:\.\w+)?/?$", re.IGNORECASE)
# skjema.no answers 200 with the same empty page whatever form is asked for, and a script fills it in. The address that script asks
# first, for the languages of the form, answers 200 for a form that is there and 400 for one that is not (tried on 26 Dec 2026).
_ON_SKJEMA_NO = re.compile(r"https?://skjema\.no/([\w-]+)/([\w-]+)/?", re.IGNORECASE)
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
# Scripts are left out: a site keeps the words of its error page in the scripts of every page.
_UNSEEN = re.compile(r"<(script|style|noscript|template)\b.*?(?:</\1\s*>|\Z)|<!--.*?-->", re.IGNORECASE | re.DOTALL)
_CHARSET = re.compile(rb"""<meta[^>]+charset=["']?([\w-]+)""", re.IGNORECASE)


def _spaced(text: str) -> str:
    return " ".join(html.unescape(text).split())


def read_page(reply: Reply) -> tuple[str, str]:
    """The page's title, and the words a reader sees."""
    said = re.search(r"charset=\"?([\w-]+)", reply.headers.get("content-type", ""), re.IGNORECASE)
    in_page = _CHARSET.search(reply.body[:4000])
    name = said[1] if said else in_page[1].decode("ascii") if in_page else "utf-8"
    try:
        text = reply.body.decode(name, "replace")
    except LookupError:
        text = reply.body.decode("utf-8", "replace")
    title = _TITLE.search(text)
    return _spaced(title[1])[:200] if title else "", _spaced(re.sub(r"<[^>]+>", " ", _UNSEEN.sub(" ", text)))


def _plain(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.lower()))


def names_a_form(forms: list[tuple[str | None, str | None]], text: str) -> bool:
    """Whether the page has the number or the title of one of the forms the register gives this address for."""
    words = f" {_plain(text)} "
    return any(f" {_plain(name)} " in words for form in forms for name in form if name and _plain(name))


def _is_front(url: str) -> bool:
    parts = urllib.parse.urlsplit(url)
    return parts.path.strip("/") == "" and not parts.query


def _kept_address(asked: str, final: str) -> str | None:
    """Where the redirects ended, or None when there were none. A query the site added is left out: it is often a key made for
    one visit, which says nothing to a reader and would make each week's file new."""
    if final == urllib.parse.urldefrag(asked)[0]:
        return None
    parts = urllib.parse.urlsplit(final)
    query = parts.query if parts.query == urllib.parse.urlsplit(asked).query else ""
    usual = {"http": ":80", "https": ":443"}.get(parts.scheme, "")
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc.removesuffix(usual), parts.path, query, ""))


def _empty_page_says(url: str, asker: Asker) -> tuple[str, str] | None:
    """For a page a script fills in: the verdict and why, where the site does not say that the form is there. None where it does, and for every other page."""
    if not _ON_SKJEMA_NO.match(url):
        return None
    form = _ON_SKJEMA_NO.fullmatch(url)
    if form is None:
        return "unclear", "the page is filled in by a script, and the address does not name one form"
    api = f"https://api.skjema.no/{form[1]}/cultures/{form[2]}"
    rules = asker.rules_of(api)
    if isinstance(rules, str) or not rules.allows(api):
        return "refused", "the page is filled in by a script, and this program may not ask what it asks"
    status = asker.ask("GET", api, http.cookiejar.CookieJar()).status
    if status in REFUSED:
        return "refused", "the page is filled in by a script, and the site does not let this program ask what it asks"
    if status >= 500:
        return "error", f"the page is filled in by a script, and what the script asks answered {status}"
    return None if status == 200 else ("unclear", f"the page is filled in by a script, and the site does not know the form ({status})")


def check(link: Link, asker: Asker) -> dict[str, Any]:
    """What one address answers, without the day and the places."""
    asked = urllib.parse.urldefrag(whole(link.url))[0]
    url, method, cookies = asked, asker.first_method(asked), http.cookiejar.CookieJar()

    def found(verdict: str, why: str | None = None, status: int | None = None, title: str = "", text: str | None = None) -> dict[str, Any]:
        return {"url": link.url, "verdict": verdict, "http_status": status, "final_url": _kept_address(asked, url), "page_title": title or None,
                "names_the_form": names_a_form(link.forms, f"{title} {text}") if link.forms and text is not None and verdict == "ok" else None, "why": why}

    if never := why_never(whole(link.url)):
        document = {None: "", True: "; the document it names is in the data", False: "; the document it names is not in the data, which does not say that the address is wrong"}
        return found("skipped", never + document[link.in_data])
    try:
        steps = 0
        while True:
            rules = asker.rules_of(url)
            if isinstance(rules, str):
                return found("error", rules)
            if not rules.allows(url):
                return found("refused", "robots.txt asks programs not to open this address")
            try:
                reply = asker.ask(method, url, cookies)
            except NotVerified:
                raise
            except NoAnswer:
                if method == "GET":
                    raise
                method = "GET"  # some sites drop the line on HEAD
                asker.needs_get.add(host_of(url))
                continue
            target = _target(url, reply)
            if target is not None:
                steps += 1
                if steps > MOST_REDIRECTS:
                    return found("error", f"more than {MOST_REDIRECTS} redirects", reply.status)
                url = target
                if never := why_never(url):
                    return found("skipped", "redirects to an address that is not asked for: " + never, reply.status)
                continue
            is_page = "html" in reply.headers.get("content-type", "text/html").lower()
            if method == "HEAD" and reply.status not in REFUSED and (is_page or not 200 <= reply.status < 300):
                method = "GET"  # a page is to be read, and an answer that is not yes may be about HEAD
                asker.needs_get.add(host_of(url))
                continue
            if method == "GET" and reply.status in (405, 406):  # some sites answer so to a list of what we would like
                reply = asker.ask(method, url, cookies, accept="*/*")
                if _target(url, reply) is not None:
                    return found("unclear", "redirects only when asked in another way", reply.status)
                is_page = "html" in reply.headers.get("content-type", "text/html").lower()
            break
    except NotVerified as error:
        return found("refused", f"the certificate could not be verified: {error}")
    except NoAnswer as error:
        return found("error", f"no answer: {error}")
    title, text = read_page(reply) if is_page and reply.body else ("", None)
    if reply.status in REFUSED:
        return found("refused", "the site does not let this program in", reply.status, title)
    if reply.status >= 500:
        return found("error", None, reply.status, title)
    if not 200 <= reply.status < 300:
        return found("dead" if reply.status in (404, 410) else "unclear", None, reply.status, title)
    if text is not None and _MISSING.search(f"{title} {text}"):
        return found("unclear", "the page has words that say something does not exist", reply.status, title)
    if url != asked and _MISSING_PLACE.search(urllib.parse.urlsplit(url).path):
        return found("unclear", "leads to a page the site has for addresses it cannot show", reply.status, title)
    if _is_front(url) and not _is_front(asked):
        return found("moved_home", "leads to the front page of a site", reply.status, title)
    try:
        doubt = _empty_page_says(url, asker)
    except NoAnswer as error:
        doubt = "error", f"no answer: {error}"
    if doubt:
        return found(*doubt, reply.status, title)
    return found("ok", None, reply.status, title, text)


def check_all(links: Mapping[str, Link], asker: Asker, today: str, say: Callable[[str], None] = lambda _: None,
              before: Mapping[str, Mapping[str, Any]] | None = None, minutes: float = MINUTES) -> list[dict[str, Any]]:
    """Every link, hosts side by side and the links of one host in turn. What did not answer is tried once more at the end.

    When the time is out, an address that was not reached keeps its record in ``before``, and has none when there is none there."""
    before = before or {}
    found: dict[str, dict[str, Any]] = {}

    def round_of(some: list[Link], minutes: float) -> None:
        ends = asker.clock() + minutes * 60
        by_host: dict[str, list[Link]] = defaultdict(list)
        for link in some:
            url = whole(link.url)
            by_host["" if why_never(url) else host_of(url)].append(link)

        def one_host(name: str) -> None:
            for link in by_host[name]:
                if name and asker.clock() >= ends:  # what is never asked takes no time
                    return
                found[link.url] = check(link, asker)

        with ThreadPoolExecutor(HOSTS_AT_ONCE) as pool:
            for job in [pool.submit(one_host, name) for name in sorted(by_host, key=lambda name: -len(by_host[name]))]:
                job.result()

    round_of(sorted(links.values(), key=lambda link: before.get(link.url, {}).get("checked_on", "")), minutes)
    again = [links[url] for url, record in found.items() if record["verdict"] == "error"]
    say(f"{len(found)} of {len(links)} addresses looked at; {len(again)} without an answer are tried once more")
    round_of(again, SECOND_ROUND_MINUTES)
    records = {url: {**record, "checked_on": today} for url, record in found.items()}
    kept = {url: dict(before[url]) for url in links if url not in found and url in before}
    say(f"not reached in the time: {len(links) - len(found)}, of which {len(kept)} keep their record from before")
    return [{**record, "carried_by": links[url].carried_by, "places": links[url].places} for url, record in sorted({**kept, **records}.items())]


# --- the stored copy, for the build ----------------------------------------------------------------------------------------

STORED = "https://github.com/yazzamanz/opengovernancelab/releases/download/link-status/link_status.jsonl.gz"
OLD_DAYS = 21  # three weekly runs; an answer older than this says nothing of the link today and is not used
MOST_BYTES = 100_000_000


def download(address: str, tries: int = 3, wait: float = 20.0, sleep: Callable[[float], None] = time.sleep) -> bytes | None:
    """The stored file, or None when there is none. It is away for a moment while it is replaced, so a 404 is asked again."""
    for left in range(tries - 1, -1, -1):
        try:
            with urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": "opengovernancelab-build"}), timeout=60) as answer:
                return answer.read(MOST_BYTES)
        except urllib.error.HTTPError as error:
            if not left:
                if error.code == 404:
                    return None
                raise
        except (OSError, http.client.HTTPException):
            if not left:
                raise
        sleep(wait)
    return None


def parts_from(site: str) -> Callable[[str], bytes]:
    """Fetches a part of the list of links from the site the list came from."""
    def fetch(name: str) -> bytes:
        data = download(f"{site.rstrip('/')}/{name}")
        if data is None:
            raise ValueError(f"{name} is not on {site}")
        return data
    return fetch


def unpack(packed: bytes) -> list[dict[str, Any]]:
    """The records. gzip's own checksum says whether the file is whole; ValueError when it is not, or is something else."""
    try:
        records = [json.loads(line) for line in gzip.decompress(packed).decode("utf-8").splitlines()]
        for r in records:
            date.fromisoformat(r["checked_on"])
            if r["verdict"] not in VERDICTS or not r["url"]:
                raise ValueError("a record without a verdict or an address")
    except (OSError, EOFError, zlib.error, KeyError, TypeError, ValueError) as error:
        raise ValueError(f"{type(error).__name__}: {error}") from error
    if not records:
        raise ValueError("it holds no records")
    return records


def read_stored(address: str, out: Path, today: str) -> int:
    out.mkdir(parents=True, exist_ok=True)
    file = out / "link_status.jsonl"
    file.unlink(missing_ok=True)  # nothing from an earlier build is taken for this one
    try:
        packed = download(address)
        if packed is None:
            print(f"NO STORED CHECK YET at {address}: the build says nothing of its links. The workflow link-status writes it.")
            return 0
        stored = unpack(packed)
    except (OSError, ValueError, http.client.HTTPException) as error:
        print(f"error: the stored link check could not be read: {error}", file=sys.stderr)
        return 1
    age = {r["url"]: (date.fromisoformat(today) - date.fromisoformat(r["checked_on"])).days for r in stored}
    records = [r for r in stored if age[r["url"]] <= OLD_DAYS]
    if len(records) < len(stored):
        print(f"TOO OLD: {len(stored) - len(records)} of {len(stored)} answers are more than {OLD_DAYS} days old and are left out; nothing is said of those links.")
    if not records:
        return 0
    file.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in records), "utf-8")
    counts = ", ".join(f"{sum(r['verdict'] == v for r in records)} {v}" for v in VERDICTS)
    days = [age[r["url"]] for r in records]
    print(f"link check: {len(records)} addresses ({counts}), asked between {max(days)} and {min(days)} days ago")
    return 0


# --- the command ---------------------------------------------------------------------------------------------------------


def too_few_answers(records: list[Mapping[str, Any]]) -> str | None:
    asked = [r for r in records if r["verdict"] != "skipped"]
    silent = sum(1 for r in asked if r["verdict"] == "error" and r["http_status"] is None)
    return f"{silent} of {len(asked)} addresses gave no answer; the network here is not to be trusted" if silent * 2 > len(asked) else None


def write(records: list[Mapping[str, Any]], out: Path, today: str) -> dict[str, Any]:
    # Only ASCII: a few letters outside it would end a line for a program that reads the file line by line.
    body = "".join(json.dumps(r, sort_keys=True) + "\n" for r in records).encode("utf-8")
    summary = {"checked_on": today, "checker": USER_AGENT, "addresses": len(records), "asked_today": sum(1 for r in records if r["checked_on"] == today), "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(),
               "verdicts": {v: sum(1 for r in records if r["verdict"] == v) for v in VERDICTS}}
    out.mkdir(parents=True, exist_ok=True)
    (out / "link_status.jsonl").write_bytes(body)
    (out / "link_status.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", "utf-8")
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    checker = commands.add_parser("check", help="ask for every outside link the portal carries")
    checker.add_argument("links", type=Path, help="data/outside_links.json from an exported folder or from the site")
    checker.add_argument("--site", default=os.environ.get("SITE", ""), help="where the parts of the list are fetched when they are not beside it (default: the environment's SITE)")
    checker.add_argument("--out", type=Path, required=True, help="the folder to write link_status.jsonl and link_status.json in")
    checker.add_argument("--only", default="", help="only addresses that hold this text, for a look at one site")
    checker.add_argument("--before", type=Path, help="link_status.jsonl from the last check; a file that is not there is no check")
    checker.add_argument("--minutes", type=float, default=MINUTES, help="ask for no new address after this")
    reader = commands.add_parser("read", help="fetch the stored result for a build")
    reader.add_argument("--out", type=Path, required=True)
    reader.add_argument("--address", default=STORED)
    args = parser.parse_args(argv)
    if args.command == "read":
        return read_stored(args.address, args.out, datetime.now(timezone.utc).date().isoformat())
    try:
        links = {url: link for url, link in read(args.links, parts_from(args.site) if args.site else None).items() if args.only in url}
        lines = args.before.read_text("utf-8").splitlines() if args.before and args.before.is_file() else []
        before = {record["url"]: record for record in map(json.loads, lines)}
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException) as error:
        print(f"link_status: the list of links or the last check could not be read: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    if not links:
        print("link_status: the list holds no links", file=sys.stderr)
        return 1
    today = datetime.now(timezone.utc).date().isoformat()
    records = check_all(links, Asker(), today, lambda line: print(line, file=sys.stderr, flush=True), before, args.minutes)
    if why := too_few_answers([r for r in records if r["checked_on"] == today]):
        print(f"link_status: {why}. Nothing is written.", file=sys.stderr)
        return 1
    print(json.dumps(write(records, args.out, today), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
