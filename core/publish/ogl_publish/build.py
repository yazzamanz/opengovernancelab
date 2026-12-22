"""A build: pinned inputs in, checked tables and a manifest out, published only when every check passes.

The build's id is a checksum of what went in and what came out. Two runs on the same inputs with the same
code give the same id and the same bytes, and a build folder is never changed once it is written.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import VERSION, privacy
from .tables import Table, write_table


class BuildFailed(RuntimeError):
    """A hard check did not pass. The build is kept for reading the reason, and it is not published."""


# The ground on which a public body's text is quoted when it states no licence for it (the owner's rule of 22 Dec 2026, issue
# #456). It is this project's reading of the law and no statement of the publisher's, so it never makes ``licence_verified`` true.
# The main ground first (the operator's decision on issue #456, 22 Dec 2026): § 14 first paragraph leaves statements and the like on the
# exercise of public authority, given by a public authority, without copyright; offentleglova § 7 is the rule on access and reuse
# beside it; § 29, the right to quote with the source named, is the fallback. § 7 alone does not lift a copyright.
PUBLIC_STATEMENTS = "åndsverkloven § 14 første ledd; offentleglova § 7; åndsverkloven § 29"
OPEN_DOCUMENTS = "offentleglova/vidarebruk"  # § 7: what the public may see may be reused, unless another law or a third party's right stands in the way
NOT_PROTECTED = "åndsverkloven § 14"  # laws, regulations, decisions, and statements and the like on the exercise of public authority have no copyright
REUSE_BASES = (PUBLIC_STATEMENTS, OPEN_DOCUMENTS, NOT_PROTECTED)
REUSE_NOTE = "The ground is this project's reading of the law. It is not a lawyer's opinion, and the publisher has not stated it."
_NOT_FOR_THESE = re.compile(r"\(.*\b(?:not stated|not confirmed|not marked verified for these pages)\b.*\)")


def licence_stated(licence: str | None) -> bool:
    """Whether the publisher states a licence for the very thing the build reads. "NLOD-2.0 (not stated for these files …)" is none."""
    return licence is not None and not _NOT_FOR_THESE.search(licence)


@dataclass(frozen=True)
class Input:
    """One file the build reads, with the terms it comes under.

    ``licence_verified`` is true only when the publisher has confirmed the licence in writing or states it for
    this very file; the contract has the list. An answer built on the input carries the flag as it stands here.
    ``reuse_basis`` is one of ``REUSE_BASES`` when the publisher states no licence for it, and None when it does.
    """

    name: str
    path: str
    source: str
    licence: str | None
    licence_verified: bool
    attribution: str
    as_of: str | None = None  # when the source last changed the data, where it says so
    retrieved_at: str | None = None
    # A checksum the caller made of what the file says, for a file that also holds when it was fetched: the same
    # content fetched another night then gives the same build. sha256_covers says in words what it was made of.
    # With neither, the checksum is of the file's bytes.
    content_sha256: str | None = None
    sha256_covers: str | None = None
    reuse_basis: str | None = None
    reuse_note: str | None = field(init=False, default=None)  # stands wherever a ground does

    def __post_init__(self) -> None:
        object.__setattr__(self, "reuse_note", REUSE_NOTE if self.reuse_basis else None)


def code_sha256() -> str:
    """A checksum of this package's own source, so that a changed step or check gives another build id."""
    digest = hashlib.sha256()
    package = Path(__file__).resolve().parent
    for path in sorted(package.rglob("*.py")):
        digest.update(path.relative_to(package).as_posix().encode("utf-8") + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


class Build:
    def __init__(self, inputs: Iterable[Input]) -> None:
        self.inputs = list(inputs)
        self.input_sha256 = {i.name: i.content_sha256 or sha256_of(Path(i.path)) for i in self.inputs}
        self.tables: dict[str, Table] = {}
        self._rows: dict[str, list[Mapping[str, Any]]] = {}
        self.checks: list[dict[str, Any]] = []
        self.notes: dict[str, Any] = {}

    def input(self, name: str) -> Input:
        return next(i for i in self.inputs if i.name == name)

    def state(self, name: str, **terms: Any) -> None:
        """Set what the build says about an input from the input itself, for example ``as_of`` read from the file."""
        self.inputs = [replace(i, **terms) if i.name == name else i for i in self.inputs]
        self.input(name)

    def add(self, table: Table, rows: Iterable[Mapping[str, Any]]) -> None:
        if table.name in self.tables:
            raise BuildFailed(f"table {table.name!r} is written twice")
        for source in table.sources:
            self.input(source)  # a table may only name an input the build has
        self.tables[table.name] = table
        self._rows[table.name] = list(rows)

    def rows(self, name: str) -> list[Mapping[str, Any]]:
        return self._rows[name]

    def check(self, name: str, passed: bool, detail: str = "") -> None:
        """A hard check. All of them are run and written down; one that fails stops publication."""
        self.checks.append({"check": name, "passed": bool(passed), "detail": detail})

    def check_none(self, name: str, offenders: Iterable[Any]) -> None:
        """A hard check that passes when nothing offends. The detail says how many did and shows the first five."""
        found = list(offenders)
        self.check(name, not found, f"{len(found)} offending" + (f", first: {found[:5]}" if found else ""))

    def _privacy_checks(self) -> list[dict[str, Any]]:
        """One hard check per table that no step has to ask for (issue #258): no person, no small count of readers, no protected trait."""
        checks = []
        for name, table in sorted(self.tables.items()):
            sources = [*table.sources, *(self.input(s).source for s in table.sources)]
            found = list(privacy.table_faults(table, self._rows[name], sources))
            checks.append({"check": f"privacy: {name} holds no field about a person the contract does not name, no small count of readers and no protected trait",
                           "passed": not found, "detail": "; ".join(found[:5])})
        # The notes are published in data/build.json, so what would stop the export stops the build.
        found = sorted(set(privacy.value_faults("data/build.json", self.notes)))
        checks.append({"check": "privacy: the build's notes hold none of these either", "passed": not found, "detail": "; ".join(found[:5])})
        return checks

    def _terms_checks(self) -> list[dict[str, Any]]:
        """Two hard checks no step has to ask for (issue #456): nothing is shown without a licence or a ground for reuse, and a ground is no licence."""
        without = [i.name for i in self.inputs if not licence_stated(i.licence) and i.reuse_basis not in REUSE_BASES]
        both = [i.name for i in self.inputs if i.reuse_basis is not None and (i.licence_verified or licence_stated(i.licence))]
        return [{"check": "terms: every input has a licence its publisher states, or names the ground on which it is reused", "passed": not without, "detail": ", ".join(without)},
                {"check": "terms: a ground for reuse stands only where the publisher states no licence", "passed": not both, "detail": ", ".join(both)}]

    def write(self, root: Path) -> Path:
        """Write the build under ``root`` in a folder named by its id. Raises BuildFailed after writing when a check failed."""
        scratch = root / f".writing-{os.getpid()}"
        written = [write_table(table, self._rows[name], scratch / "tables") for name, table in sorted(self.tables.items())]
        # The id covers everything an answer from this build can say: the bytes that went in, what the build states
        # about each input (licence, whether it is verified, dates, attribution), the tables, and the code.
        stated = [dict({k: v for k, v in asdict(i).items() if k != "content_sha256"}, path=Path(i.path).name, sha256=self.input_sha256[i.name])
                  for i in self.inputs]
        code = code_sha256()
        checks = self.checks + self._terms_checks() + self._privacy_checks()
        identity = json.dumps({"code": code, "inputs": stated, "tables": {w["table"]: w["sha256"] for w in written},
                               "checks": checks, "notes": self.notes}, sort_keys=True, ensure_ascii=False)
        build_id = "b" + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]
        passed = all(c["passed"] for c in checks)
        manifest = {
            "build_id": build_id,
            "code_version": VERSION,
            "code_sha256": code,
            "passed": passed,
            "inputs": stated,
            "tables": [dict(w, description=self.tables[w["table"]].description, sources=list(self.tables[w["table"]].sources),
                            key=list(self.tables[w["table"]].key), indexes=[list(i) for i in self.tables[w["table"]].indexes],
                            search=list(self.tables[w["table"]].search), columns=[asdict(c) for c in self.tables[w["table"]].columns])
                       for w in written],
            "checks": checks,
            "notes": self.notes,
        }
        text = json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        (scratch / "build.json").write_text(text, "utf-8")
        target = root / build_id
        if target.exists():
            # The id covers the whole manifest, so a folder with this id must hold this manifest. If it does not, the
            # folder was changed after it was written, and nothing is put on top of it.
            same = (target / "build.json").read_text("utf-8") == text
            for path in sorted(scratch.rglob("*"), reverse=True):
                path.unlink() if path.is_file() else path.rmdir()
            scratch.rmdir()
            if not same:
                raise BuildFailed(f"the folder {target} exists and its manifest is not the one this build gives; it is left as it is")
        else:
            scratch.rename(target)
        if not passed:
            failed = [c for c in checks if not c["passed"]]
            raise BuildFailed(f"build {build_id} failed {len(failed)} check(s): "
                              + "; ".join(f"{c['check']}: {c['detail'] or 'no detail given'}" for c in failed))
        return target


def publish(root: Path, build_dir: Path) -> dict[str, Any]:
    """Point ``current.json`` at a build that passed. A build that did not pass is refused, and the pointer stays."""
    manifest = json.loads((build_dir / "build.json").read_text("utf-8"))
    if not manifest["passed"]:
        raise BuildFailed(f"build {manifest['build_id']} did not pass its checks and is not published")
    pointer = {"build_id": manifest["build_id"], "published_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    scratch = root / ".current.json.writing"
    scratch.write_text(json.dumps(pointer, indent=2) + "\n", "utf-8")
    scratch.replace(root / "current.json")  # one step: a reader sees the old build or the new one, never half
    return pointer


Step = Callable[[Build, Mapping[str, Any]], None]
