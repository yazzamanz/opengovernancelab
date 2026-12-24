"""What a source answered in the last good run, for a build in which it cannot be read (issues #432 and #547).

A build that asks a source keeps the files of each good run in a folder that lives from one build to the next. When the source then
cannot be read, those files are used: only when they are whole, come from a run that passed its checks, and are at most
``OLDEST_DAYS`` days old. They keep the time they were read, so that the portal can show that day.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from datetime import date
from pathlib import Path
from typing import Any

OLDEST_DAYS = 14  # what was read longer ago than this does not stand in for a source that cannot be read


class NoLastGood(ValueError):
    """Why nothing that was kept can be used."""


def _good(folder: Path, records: str, manifest: str) -> tuple[bytes, bytes, dict[str, Any]]:
    try:
        body, text = (folder / records).read_bytes(), (folder / manifest).read_bytes()
        said = json.loads(text)
        if said["ok"] is not True or said["outputs"][records]["sha256"] != hashlib.sha256(body).hexdigest():
            raise ValueError("it is not the whole result of a good run")
        date.fromisoformat(said["retrieved_at"][:10])
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise NoLastGood(f"{type(error).__name__}: {error}") from error
    return body, text, said


def _put(folder: Path, records: str, manifest: str, body: bytes, text: bytes) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / records).write_bytes(body)
    (folder / manifest).write_bytes(text)


def keep(out: Path, kept: Path, records: str, manifest: str) -> str | None:
    """Keep the files of this run for a later one. Gives back why they were not kept, or None. It never stops a run."""
    try:
        body, text, _ = _good(out, records, manifest)
        _put(kept, records, manifest, body, text)
    except (OSError, NoLastGood) as error:
        return str(error)
    return None


def use(kept: Path, out: Path, records: str, manifest: str, today: date, same: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Put the files of the last good run in ``out`` and give back their manifest. ``same`` is what the manifest must say, for a
    run that asks for something else on another day. Raises NoLastGood, and then nothing is written."""
    body, text, said = _good(kept, records, manifest)
    day = said["retrieved_at"][:10]
    if not 0 <= (today - date.fromisoformat(day)).days <= OLDEST_DAYS:
        raise NoLastGood(f"it was read on {day}, more than {OLDEST_DAYS} days ago")
    for key, value in (same or {}).items():
        if said.get(key) != value:
            raise NoLastGood(f"it has {key} {said.get(key)!r}, and this run {value!r}")
    _put(out, records, manifest, body, text)
    return said
