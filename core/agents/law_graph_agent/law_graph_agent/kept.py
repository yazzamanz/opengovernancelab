"""What a reader found in each file of a pack, kept for the next build (issue #432).

Lovdata rebuilds its packs every night, and most nights a few of the six thousand files in them have changed. A reader
that turns one file into one answer need not read the others again.

    kept = Kept.from_environment("eu-acts", rules=[Path(__file__)])
    for answer in kept.each(files, read_one):   # files: (name, text) pairs; read_one: (name, text) -> something JSON can hold
        ...

An answer is found again by a checksum of the file's name, its text and **the rules**: the source of this package, of the
modules named in ``rules``, and the versions of Python and of every installed package. A changed file is read anew, and so
is every file when a line of the rules has changed. Nothing has to be counted up by hand.

The store is one SQLite file per reader in the folder ``OGL_KEPT_DIR`` names. Without it nothing is kept and every file is
read. A store that is damaged, or cannot be opened or written, is as good as none: the answers are the same, only slower.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.metadata
import json
import os
import platform
import sqlite3
import sys
import zlib
from collections import deque
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import Executor, Future
from pathlib import Path
from typing import Any

ENVIRONMENT = "OGL_KEPT_DIR"
FORMAT = "1"

Item = tuple[str, str]  # the name of a file in the pack, and its text


def rules_sha256(modules: Iterable[Path] = ()) -> str:
    """A checksum of everything but the file that decides what a reader finds in it."""
    package = Path(__file__).resolve().parent
    packages = sorted({f"{d.metadata['Name']} {d.version}" for d in importlib.metadata.distributions()})
    digest = hashlib.sha256(json.dumps([FORMAT, sys.version, platform.machine(), packages]).encode("utf-8"))
    for path in [*sorted(p for p in package.rglob("*") if p.suffix in (".py", ".yaml")), *(Path(m).resolve() for m in modules)]:
        digest.update(path.name.encode("utf-8") + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()


def _as_text(read: Callable[[Item], Any], item: Item) -> str:
    return json.dumps(read(item), ensure_ascii=False)


class Kept:
    """The answers of one reader. ``folder`` None keeps nothing."""

    def __init__(self, folder: Path | None, reader: str, rules: Iterable[Path] = ()) -> None:
        self.rules = rules_sha256(rules) if folder else ""
        self.reader = reader
        self.found = self.read = 0
        self.path = folder / f"{reader}.sqlite" if folder else None
        self.db: sqlite3.Connection | None = None
        if self.path:
            try:
                self.db = self._open()
            except (sqlite3.Error, OSError):  # not a store, or a damaged one: begin again, and go without if that fails too
                with contextlib.suppress(OSError):
                    self.path.unlink(missing_ok=True)
                with contextlib.suppress(sqlite3.Error, OSError):
                    self.db = self._open()

    @classmethod
    def from_environment(cls, reader: str, rules: Iterable[Path] = ()) -> Kept:
        folder = os.environ.get(ENVIRONMENT)
        return cls(Path(folder) if folder else None, reader, rules)

    def _open(self) -> sqlite3.Connection:
        assert self.path is not None
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path)
        try:
            db.execute("PRAGMA synchronous = OFF")  # a store lost in a crash is a slower build, nothing more
            db.execute("CREATE TABLE IF NOT EXISTS kept (key TEXT PRIMARY KEY, rules TEXT NOT NULL, sha256 TEXT NOT NULL, answer BLOB NOT NULL)")
            db.execute("DELETE FROM kept WHERE rules <> ?", (self.rules,))  # nothing read by other rules is ever asked for
        except sqlite3.Error:
            db.close()
            raise
        return db

    def key(self, item: Item) -> str:
        digest = hashlib.sha256(self.rules.encode("ascii"))
        for part in item:
            data = part.encode("utf-8", "surrogatepass")
            digest.update(len(data).to_bytes(8, "big") + data)
        return digest.hexdigest()

    def _get(self, key: str) -> str | None:
        if self.db is None:
            return None
        try:
            row = self.db.execute("SELECT sha256, answer FROM kept WHERE key = ?", (key,)).fetchone()
            text = zlib.decompress(row[1]) if row else None
        except (sqlite3.Error, zlib.error, TypeError):
            return None
        return text.decode("utf-8") if text is not None and hashlib.sha256(text).hexdigest() == row[0] else None

    def _put(self, key: str, text: str) -> None:
        if self.db is None:
            return
        data = text.encode("utf-8")
        try:
            self.db.execute("INSERT OR REPLACE INTO kept VALUES (?, ?, ?, ?)", (key, self.rules, hashlib.sha256(data).hexdigest(), zlib.compress(data, 1)))
        except sqlite3.Error:
            self._close()

    def _close(self) -> None:
        if self.db is not None:
            with contextlib.suppress(sqlite3.Error):
                self.db.close()
            self.db = None

    def each(self, items: Iterable[Item], read: Callable[[Item], Any], pool: Executor | None = None, forget: bool = True) -> Iterator[Any]:
        """``read(item)`` for every item, in their order, from the store where it has it.

        With a ``pool`` the files that must be read are read in its processes. ``forget`` drops the answers no item asked
        for once all have been given, so that the store holds the newest pack and no more. When the store is in use, an
        answer comes back as JSON gives it (a tuple as a list) whether it was kept or read now."""
        if self.path is None:
            yield from pool.map(read, items, chunksize=16) if pool else map(read, items)
            return
        asked: list[str] = []
        waiting: deque[tuple[str, str | Future[str] | None, Item | None]] = deque()
        for item in items:
            key = self.key(item)
            asked.append(key)
            text = self._get(key)
            if text is not None:
                self.found += 1
            else:
                self.read += 1
            entry = (key, text if text is not None else pool.submit(_as_text, read, item) if pool else None, None if text is not None or pool else item)
            if pool:
                waiting.append(entry)
            else:
                yield self._answer(entry, read)
        while waiting:
            yield self._answer(waiting.popleft(), read)  # let go of each answer as it is given
        self._finish(asked if forget else None)
        print(f"[store] {self.reader}: {self.found} of {self.found + self.read} files taken from the store", file=sys.stderr)

    def _answer(self, entry: tuple[str, str | Future[str] | None, Item | None], read: Callable[[Item], Any]) -> Any:
        key, text, item = entry
        if isinstance(text, str):
            return json.loads(text)
        new = text.result() if isinstance(text, Future) else _as_text(read, item)  # type: ignore[arg-type]
        self._put(key, new)
        return json.loads(new)

    def _finish(self, asked: list[str] | None) -> None:
        if self.db is None:
            return
        try:
            if asked is not None:
                self.db.execute("CREATE TEMP TABLE asked (key TEXT PRIMARY KEY)")
                self.db.executemany("INSERT OR IGNORE INTO asked VALUES (?)", ((key,) for key in asked))
                gone = self.db.execute("DELETE FROM kept WHERE key NOT IN (SELECT key FROM asked)").rowcount
                self.db.execute("DROP TABLE asked")
            self.db.commit()
            if asked is not None and gone > len(asked) // 10:
                self.db.execute("VACUUM")
        except sqlite3.Error:
            pass
        self._close()
