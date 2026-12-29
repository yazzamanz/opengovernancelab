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
from ssb_pxweb import pxweb

from . import __version__

ROBOT = "opengovernancelab-tvilling-pack"
NAME = {"User-Agent": f"{ROBOT}/{__version__}"}
PAGE = 1000  # features in one answer from a map service

__all__ = ["Patience", "SourceError", "Web"]


def without_question(text: str) -> str:
    """What was asked can hold the numbers of one-person firms, and both the log and the pack are public."""
    return re.sub(r"\?\S+", "?…", text)


@dataclass
class Patience:
    """For one source: how long one answer may take, and until when it is asked again (``time.monotonic``). The waits grow, and the last one is used for the rest."""
    until: float
    timeout: float = 300.0
    waits: tuple[float, ...] = (30.0, 60.0, 120.0, 300.0, 600.0)


def status_of(error: BaseException) -> int | None:
    return error.__cause__.code if isinstance(error.__cause__, HTTPError) else None


def _once(address: str, headers: dict[str, str], timeout: float) -> bytes:
    try:
        with urlopen(Request(address, headers=headers), timeout=timeout) as answer:
            return answer.read()
    except (OSError, HTTPException) as error:
        raise SourceError(f"{address} could not be read: {type(error).__name__}: {error}") from error


def again(get: Callable[[], bytes], patience: Patience | None = None) -> bytes:
    """Ask, and ask again after a while when the source did not answer. A refusal (403) or a page that is not there is an answer, and is not asked for again."""
    waits = iter(asked.WAITS) if patience is None else chain(patience.waits, repeat(patience.waits[-1]))
    while True:
        try:
            return get()
        except SourceError as error:
            code, wait = status_of(error), next(waits, None)
            if wait is None or (code is not None and 400 <= code < 500 and code != 429) or (patience and time.monotonic() + wait > patience.until):
                raise
            print(f"{str(error)[-200:]}. Asked again in {wait:.0f} seconds.", file=sys.stderr, flush=True)
            time.sleep(wait)


class Web:
    def __init__(self, cache: Path | None = None) -> None:
        self.cache = cache
        self.pauses: dict[str, float] = {}  # seconds between two questions to a host whose robots.txt asks for it

    def bytes(self, address: str, timeout: float = 120.0, headers: dict[str, str] | None = None, check: Callable[[bytes], object] | None = None, patience: Patience | None = None) -> bytes:
        """What the address answers. ``check`` raises SourceError when the answer is an error in the form of an answer: it is asked again like any other fault, and not kept.
        ``patience`` is for a source that is sometimes away for an hour."""
        file = self.cache / hashlib.sha256(address.encode("utf-8")).hexdigest()[:24] if self.cache else None
        if file and file.is_file():
            return file.read_bytes()

        def get() -> bytes:
            time.sleep(self.pauses.get(urlsplit(address).netloc, 0))
            try:
                asking = {**NAME, **(headers or {})}
                body = _once(address, asking, patience.timeout) if patience else asked.fetch(address, headers=asking, timeout=timeout)
            except SourceError as error:
                raise SourceError(without_question(str(error))) from error.__cause__
            if check:
                check(body)
            return body
        body = again(get, patience)
        if file:
            file.parent.mkdir(parents=True, exist_ok=True)
            part = file.with_name(file.name + ".part")
            part.write_bytes(body)
            part.rename(file)
        return body

    def robots(self, site: str, *paths: str) -> None:
        """Read a site's robots.txt before anything else there, and keep the pause it asks for. A site that has none (404) closes nothing. When the file cannot be read, or closes
        one of the paths, nothing is asked."""
        rules = RobotFileParser()
        try:
            rules.parse(self.text(f"{site}/robots.txt").splitlines())
        except SourceError as error:
            if status_of(error) not in (404, 410):
                raise
            rules.parse([])
        if closed := [path for path in paths if not rules.can_fetch(ROBOT, f"{site}{path}")]:
            raise SourceError(f"{site}/robots.txt closes {', '.join(closed)} to programs")
        self.pauses[urlsplit(site).netloc] = float(rules.crawl_delay(ROBOT) or 0)

    def json(self, address: str, check: Callable[[Any], object] | None = None, patience: Patience | None = None, **question: Any) -> Any:
        whole = f"{address}?{urlencode(question)}" if question else address

        def read(body: bytes) -> Any:
            try:
                return json.loads(body)
            except ValueError as error:
                raise SourceError(f"{without_question(whole)[:200]} did not answer with JSON") from error
        return read(self.bytes(whole, headers={"Accept": "application/json"}, check=lambda body: check(read(body)) if check else read(body), patience=patience))

    def arcgis(self, layer: str, **question: Any) -> Any:
        """A question to an ArcGIS map service. It says that it failed in an answer with status 200: on 29 December 2026 "400 Failed to execute query" for a layer that answered the same
        question a day before and an hour after."""
        def check(answer: Any) -> None:
            if not isinstance(answer, dict) or "error" in answer:
                raise SourceError(f"{layer} answered with an error: {str(answer)[:200]}")
        return self.json(f"{layer}/query", check=check, **question)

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
            question = {"where": where, "outFields": fields, "returnGeometry": "true", "outSR": 25833, "resultOffset": len(out), "resultRecordCount": PAGE, "f": "json"}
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
