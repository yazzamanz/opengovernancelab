"""How the programs in this folder ask a site for a page: robots.txt first, and a site that refuses programs is left alone, also after a redirect."""
from __future__ import annotations

import functools
import gzip
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from typing import Any

AGENT = os.environ.get("OGL_AGENT", "opengovernancelab-linkcheck")   # the name scripts/source_passages.mjs uses
ALTERNATIVE = "Do not go around it. Use another source, and say so in the summary."


class Refused(OSError):
    """The site does not want programs, or this project does not ask it."""


def _closed(host: str) -> str:
    if re.search(r"(^|\.)lovdata\.no$", host):
        return "no program asks for lovdata.no's pages"
    if re.search(r"(^|\.)regjeringen\.no$", host):
        return "regjeringen.no refuses programs on some networks, so it is asked on none. Use another publisher, and say in the summary what was not read"
    if re.search(r"elementscloud|onacos|360online|einnsyn", host):
        return "case papers in a meeting portal can name private persons, and these sites refuse programs"
    return ""


class _Redirects(urllib.request.HTTPRedirectHandler):
    """Each new address is judged like the first. robots.txt itself may move, but not to a site that is never asked."""

    def __init__(self, robots: bool) -> None:
        self.robots = robots

    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Any:
        why = refusal(newurl) if self.robots else _closed(urllib.parse.urlsplit(newurl).hostname or "")
        if why:
            raise Refused(f"it sends us on to {newurl}, and {why}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(address: str, timeout: int, robots: bool) -> Any:
    request = urllib.request.Request(address, headers={"User-Agent": AGENT, "Accept-Encoding": "gzip"})
    return urllib.request.build_opener(_Redirects(robots)).open(request, timeout=timeout)


def _body(answer: Any, most: int) -> bytes:
    body = answer.read(most)
    return gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body


@functools.lru_cache(maxsize=None)
def _rules(root: str) -> tuple[str, urllib.robotparser.RobotFileParser]:
    host, rules = urllib.parse.urlsplit(root).hostname or "", urllib.robotparser.RobotFileParser()
    try:
        with _open(f"{root}/robots.txt", 30, False) as answer:
            said = _body(answer, 2_000_000).decode("utf-8-sig", "replace")   # a byte order mark would hide the first line, and with it the rules for all
    except urllib.error.HTTPError as error:
        if error.code in (401, 403, 429) or error.code >= 500:
            return f"{host} refuses programs ({error.code}). {ALTERNATIVE}", rules
        said = ""
    except OSError as error:
        return f"{host} gave no answer ({error})", rules
    rules.parse([] if "<html" in said[:500].lower() else said.splitlines())
    return "", rules


def quoted(url: str) -> str:
    return urllib.parse.quote(url, safe=":/?=&%#()+,;@")


def refusal(url: str) -> str:
    """Why this address is not to be read, or nothing."""
    parts = urllib.parse.urlsplit(url)
    if why := _closed(parts.hostname or ""):
        return why
    why, rules = _rules(f"{parts.scheme}://{parts.netloc}")
    if why:
        return why
    if not all(rules.can_fetch(agent, quoted(url)) for agent in (AGENT, "ClaudeBot")):
        return f"robots.txt at {parts.hostname} closes this address. {ALTERNATIVE}"
    return ""


def get(url: str, timeout: int = 90) -> bytes:
    """The page, unpacked. Raises an OSError with the reason when it is not read."""
    if why := refusal(url):
        raise Refused(why)
    with _open(quoted(url), timeout, True) as answer:
        return _body(answer, 80_000_000)
