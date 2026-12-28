"""One way to ask, with this program's own name, on top of ``hazard_map.web``. What an earlier run in the same folder fetched is used again: for work on the program only."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from hazard_map import web as asked
from hazard_map.web import SourceError
from ssb_pxweb import pxweb

from . import __version__

NAME = {"User-Agent": f"opengovernancelab-tvilling-pack/{__version__}"}
PAGE = 1000  # features in one answer from a map service

__all__ = ["SourceError", "Web"]


class Web:
    def __init__(self, cache: Path | None = None) -> None:
        self.cache = cache

    def bytes(self, address: str, timeout: float = 120.0, headers: dict[str, str] | None = None) -> bytes:
        name = hashlib.sha256(address.encode("utf-8")).hexdigest()[:24]
        return asked.kept(self.cache, name, lambda: asked.fetch(address, headers={**NAME, **(headers or {})}, timeout=timeout))

    def json(self, address: str, **question: Any) -> Any:
        whole = f"{address}?{urlencode(question)}" if question else address
        try:
            return json.loads(self.bytes(whole, headers={"Accept": "application/json"}))
        except ValueError as error:
            raise SourceError(f"{whole[:200]} did not answer with JSON") from error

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
            answer = self.json(f"{layer}/query", **question, **({"maxAllowableOffset": thin} if thin else {}))
            if "features" not in answer:
                raise SourceError(f"{layer} answered with an error: {str(answer)[:200]}")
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
