"""One way to ask, with this program's own name, on top of ``hazard_map.web``. What an earlier run in the same folder fetched is used again: for work on the program only."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import sys
import time
import zipfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from http.client import HTTPException
from itertools import chain, repeat
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser

from hazard_map import web as asked
from hazard_map.web import SourceError
from public_services.http import _asked_to_wait
from ssb_pxweb import pxweb

from . import __version__

ROBOT = "opengovernancelab-tvilling-pack"
NAME = {"User-Agent": f"{ROBOT}/{__version__}"}
SSB_HOSTS = ("data.ssb.no", "www.ssb.no")
SSB_PAUSE = 2.1  # seconds: SSB lets one address ask 30 questions a minute (https://www.ssb.no/en/api/pxwebapiv2)
SSB_UNSAID = 60.0  # seconds after a 429 that does not say how long: the minute SSB counts in
SSB_REFUSALS = 5  # one question is not asked again after this many answers of 429
SSB_LONGEST = 900.0  # seconds: for all the tries of one question, and the longest the next one stands in line
SSB_WAITS = (30.0, 60.0, 300.0)  # seconds, when SSB did not answer
PAGE = 1000  # features in one answer from a map service

__all__ = ["Patience", "SourceError", "Web"]


def without_question(text: str) -> str:
    """What was asked can hold the numbers of one-person firms, and both the log and the pack are public."""
    return re.sub(r"\?\S+", "?…", text)


@dataclass
class Patience:
    """For one source: how long a whole answer may take, and until when it is asked (``time.monotonic``), for all its questions together. The waits grow, and the last one is used for the rest."""
    until: float
    timeout: float = 300.0
    waits: tuple[float, ...] = (30.0, 60.0, 120.0, 300.0, 600.0)


def _once(address: str, headers: dict[str, str], seconds: float) -> bytes:
    """One question, and no more than ``seconds`` for the whole answer. The timeout of ``urlopen`` is for each piece of it alone."""
    end, pieces = time.monotonic() + seconds, []
    try:
        with urlopen(Request(address, headers=headers), timeout=seconds) as answer:
            while piece := answer.read1(1 << 16):
                pieces.append(piece)
                if time.monotonic() > end:
                    raise TimeoutError("the whole answer had not come in time")
            if answer.length:  # ``read1`` says nothing of an answer that was cut short
                raise ConnectionError(f"{answer.length} bytes did not come")
    except (OSError, HTTPException) as error:
        raise SourceError(f"{without_question(address)} could not be read: {type(error).__name__}: {error}") from error
    return b"".join(pieces)


class Pacer:
    """One line for every question to SSB, also one that is asked again: ``gap`` seconds between two, and after a 429 nothing before the time SSB asked for is over."""

    def __init__(self, gap: float) -> None:
        self.gap, self.free_at = gap, float("-inf")

    def wait(self) -> None:
        left = self.free_at - time.monotonic()
        if left > SSB_LONGEST:
            raise SourceError(f"SSB asks for {left:.0f} more seconds without a question; it is not asked")
        if left > 0:
            time.sleep(left)
        self.free_at = time.monotonic() + self.gap

    def hold(self, seconds: float) -> None:
        self.free_at = max(self.free_at, time.monotonic() + seconds)


SSB = Pacer(SSB_PAUSE)  # one for the program, whichever job or ``Web`` asks


def patiently(address: str, headers: dict[str, str], patience: Patience) -> bytes:
    """Ask, and ask again after a while when the source did not answer. A refusal (403) or a page that is not there is an answer, and is not asked for again. Nothing is asked when the time is out."""
    waits = chain(patience.waits, repeat(patience.waits[-1]))
    ssb = urlsplit(address).netloc in SSB_HOSTS
    refused, faults_left = 0, int(ssb)  # SSB answers 400 now and then to a request that is right, so it is asked once more (issue #547)
    while patience.until > time.monotonic():
        if ssb:
            SSB.wait()
        if (left := patience.until - time.monotonic()) <= 0:
            break
        try:
            return _once(address, headers, min(patience.timeout, left))
        except SourceError as error:
            code, wait = error.__cause__.code if isinstance(error.__cause__, HTTPError) else None, next(waits)
            if code == 400 and faults_left:
                faults_left -= 1
            elif code is not None and 400 <= code < 500 and code != 429:
                raise
            if ssb and code is not None:
                asked_for = _asked_to_wait(error.__cause__.headers)
                if code == 429:
                    refused, wait = refused + 1, max(asked_for or SSB_UNSAID, SSB_PAUSE)
                    SSB.hold(wait)  # also when this question is given up: the next one waits too
                else:
                    wait = max(wait, asked_for)
            if refused >= SSB_REFUSALS or time.monotonic() + wait >= patience.until:
                raise
            print(f"{str(error)[-200:]}. Asked again in {wait:.0f} seconds.", file=sys.stderr, flush=True)
            time.sleep(wait)
    raise SourceError(f"{without_question(address)} was not asked: the time for this source is out")


class Web:
    def __init__(self, cache: Path | None = None) -> None:
        self.cache = cache
        self.editions: dict[str, str] = {}  # the day a source says its own file is from, by the page's file
        self.notes: list[str] = []  # what one source could not give while another could
        self.pauses: dict[str, float] = {}  # seconds between two questions to a host whose robots.txt asks for it; SSB's are paced by ``SSB``

    def bytes(self, address: str, timeout: float = 120.0, headers: dict[str, str] | None = None, patience: Patience | None = None, check: Callable[[bytes], object] | None = None) -> bytes:
        """``check`` raises SourceError when the answer is an error in the form of an answer: it is then asked for again like any other fault, and is not kept."""
        name = hashlib.sha256(address.encode("utf-8")).hexdigest()[:24]

        def fetch() -> bytes:
            time.sleep(self.pauses.get(urlsplit(address).netloc, 0))
            try:
                body = asked.fetch(address, headers={**NAME, **(headers or {})}, timeout=timeout)
            except SourceError as error:
                raise SourceError(without_question(str(error))) from error.__cause__
            if check:
                check(body)
            return body
        if patience is None and urlsplit(address).netloc in SSB_HOSTS:  # not by ``asked.fetch``, which asks again by itself and does not read how long SSB asks for
            patience = Patience(until=time.monotonic() + SSB_LONGEST, waits=SSB_WAITS)
        if patience is None:
            return asked.kept(self.cache, name, fetch)
        # Not through ``kept``: it asks three times on its own, whatever the answer was, and knows of no time that is out.
        file = self.cache / name if self.cache else None
        if file and file.is_file():
            return file.read_bytes()
        time.sleep(self.pauses.get(urlsplit(address).netloc, 0))
        body = patiently(address, {**NAME, **(headers or {})}, patience)
        if file:
            file.parent.mkdir(parents=True, exist_ok=True)
            part = file.with_name(file.name + ".part")
            part.write_bytes(body)
            part.rename(file)
        return body

    def robots(self, site: str, *paths: str) -> None:
        """Read a site's robots.txt before anything else there, and keep the pause it asks for. When it cannot be read, or closes one of the paths, nothing is asked."""
        rules = RobotFileParser()
        try:
            said = self.bytes(f"{site}/robots.txt", patience=Patience(until=time.monotonic() + 600, timeout=60, waits=(60.0, 300.0)))
            if said.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(b"<"):  # a page that asks who is there, or says that the site is closed, is no list of rules
                raise SourceError(f"{site}/robots.txt is a web page")
            rules.parse(said.decode("utf-8", "replace").splitlines())
        except SourceError as error:
            if not isinstance(error.__cause__, HTTPError) or error.__cause__.code not in (404, 410):
                raise
            rules.parse([])  # a site that has none closes nothing
        if closed := [path for path in paths if not rules.can_fetch(ROBOT, f"{site}{path}")]:
            raise SourceError(f"{site}/robots.txt closes {', '.join(closed)} to programs")
        self.pauses[urlsplit(site).netloc] = float(rules.crawl_delay(ROBOT) or 0)

    def json(self, address: str, patience: Patience | None = None, **question: Any) -> Any:
        whole = f"{address}?{urlencode(question)}" if question else address
        try:
            return json.loads(self.bytes(whole, headers={"Accept": "application/json"}, patience=patience))
        except ValueError as error:
            raise SourceError(f"{without_question(whole)[:200]} did not answer with JSON") from error

    def arcgis(self, layer: str, **question: Any) -> Any:
        """A question to an ArcGIS map service. It says that it failed in an answer with status 200: on 29 December 2026 "400 Failed to execute query" for a layer that answered the same
        question a day before and an hour after."""
        address = f"{layer}/query?{urlencode({**question, 'f': 'json'})}"

        def answer(body: bytes) -> Any:
            try:
                said = json.loads(body)
            except ValueError as error:
                raise SourceError(f"{layer} did not answer with JSON") from error
            if not isinstance(said, dict) or "error" in said:
                raise SourceError(f"{layer} answered with an error: {str(said)[:200]}")
            return said
        return answer(self.bytes(address, headers={"Accept": "application/json"}, check=answer))

    def text(self, address: str) -> str:
        return self.bytes(address).decode("utf-8", "replace")

    def gml(self, address: str) -> dict[str, bytes]:
        """The GML files of a zip from Geonorge, by name."""
        with zipfile.ZipFile(io.BytesIO(self.bytes(address, timeout=600))) as archive:
            return {name: archive.read(name) for name in archive.namelist() if name.endswith((".gml", ".geojson"))}

    def csv(self, address: str, needs: tuple[str, ...]) -> list[dict[str, str]]:
        rows = list(csv.DictReader(io.StringIO(self.bytes(address).decode("utf-8-sig"))))
        if not rows or any(name not in rows[0] for name in needs):
            raise SourceError(f"{address[:200]} is not the table it was: it lacks one of {', '.join(needs)}")
        return rows

    def features(self, layer: str, fields: str = "*", where: str = "1=1", thin: int = 0) -> list[dict[str, Any]]:
        """Every feature of a layer of an ArcGIS map service, in EPSG:25833. ``thin`` is how many metres a line may be moved by the service."""
        out: list[dict[str, Any]] = []
        while True:
            question = {"where": where, "outFields": fields, "returnGeometry": "true", "outSR": 25833, "resultOffset": len(out), "resultRecordCount": PAGE}
            answer = self.arcgis(layer, **question, **({"maxAllowableOffset": thin} if thin else {}))
            out += answer["features"]
            if not answer["features"] or not answer.get("exceededTransferLimit"):
                return out

    def ssb(self, table: str, **selection: Any) -> dict[tuple[str, ...], Any]:
        """The cells of a table by their codes, in the order the selection names the variables. A variable that is left out is summed by SSB."""
        dataset = pxweb.fetch(table, selection, self.json)
        order = [dataset["id"].index(name) for name in selection]
        return {tuple(cell[i] for i in order): value for cell, value in pxweb.cells(dataset)}


def blocks(document: bytes, name: str) -> Iterator[str]:
    """Each feature called ``app:name`` in a GML file, as text. The files are flat and large, and only a few fields of each feature are read."""
    text = document.decode("utf-8")
    for m in re.finditer(rf"<app:{name} gml:id.*?</app:{name}>", text, re.S):
        yield m[0]
