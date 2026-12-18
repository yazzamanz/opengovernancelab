#!/usr/bin/env python3
"""Lint Open Governance Lab documents.

Every markdown file under ``docs/{adr,design,research,lab,contract,notes}/``,
including subfolders and any ``.md`` casing, must have YAML front matter and a
row in ``docs/INDEX.md``. CI runs this module with no flags.

One temporary exception: the exact bytes of PR #21's lab report, pinned by
sha256 below, and only while that file has no row in ``docs/INDEX.md``.
Once it is indexed, it needs front matter like every other governed file.
A metadata table is accepted only for PR #22's ADR path, and only as the
first block, with an exact status word, a Date row, and a Related row.

The private-canvas check is a byte search for ``cursor.com`` immediately
followed by ``/canvas``. This script does not write that URL into ``docs/``.
"""

from __future__ import annotations

import datetime
import hashlib
import re
import sys
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path

import yaml

CONVENTION_DIRS = ("adr", "design", "research", "lab", "contract", "notes")
ALLOWED_TYPES = set(CONVENTION_DIRS)
ALLOWED_STATUS = {"draft", "proposed", "accepted", "superseded", "rejected"}
# Temporary. PR #21's lab report has no YAML. These exact bytes are exempt
# only while the file has no docs/INDEX.md row.
LAB_ALLOWLIST = {
    "docs/lab/public-services-lab-2026-12-18.md":
    "9b078f5f829c491340903a8fea9cf1091e998a6e0bca43b47f110609e3d25051",
}
ADR_TABLE_PATH = "docs/adr/0001-national-core-vs-tenant-configuration.md"
ALLOWED_KINDS = {"independent", "government", "vendor", "owner"}
BLANK = {"", "—", "–", "-", "n/a", "na", "none"}
CANVAS_NEEDLE = b"cursor.com/canvas"

_FRONT_MATTER = re.compile(r"\A---[ \t]*\r?\n(.*?\r?\n)---[ \t]*\r?\n", re.DOTALL)
_FENCE = re.compile(r"```.*?```|~~~.*?~~~", re.DOTALL)
_INLINE_CODE = re.compile(r"`[^`\n]*`")
_MARKDOWN_LINK = re.compile(r"!?\[[^\]]*\]\(([^)]*)\)")
_REF_DEF = re.compile(r"(?m)^[ ]{0,3}\[[^\]]+\]:[ \t]*(\S+)")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_SLUG = re.compile(r"[a-z0-9][a-z0-9-]*")


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class IndexRow:
    path: str
    doc_type: str
    status: str | None
    date: str | None
    issues: frozenset[int]
    prs: frozenset[int]


def lint(root: Path) -> Report:
    """Return errors and non-failing notes for the repository at ``root``."""
    report = Report()
    root = root.resolve()
    docs = root / "docs"
    if not docs.is_dir():
        report.errors.append("docs/ is missing")
        return report

    report.errors.extend(_canvas_errors(docs, root))

    texts: dict[str, str] = {}
    for path in _markdown_under(docs):
        rel = _rel(path, root)
        try:
            texts[rel] = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            report.errors.append(f"{rel}: is not valid UTF-8")

    for rel, text in texts.items():
        report.errors.extend(_link_errors(root, rel, text))

    index_path = docs / "INDEX.md"
    if "docs/INDEX.md" not in texts:
        report.errors.append("docs/INDEX.md is missing")
        rows: list[IndexRow] = []
    else:
        rows, index_errors = _parse_index(texts["docs/INDEX.md"], index_path, root)
        report.errors.extend(index_errors)

    indexed = {row.path: row for row in rows}
    on_disk = {_rel(path, root): path for path in _convention_files(docs)}

    for rel, path in on_disk.items():
        if rel not in indexed and _allowlisted(rel, path):
            continue
        text = texts.get(rel)
        if text is None:
            report.errors.append(f"{rel}: is not valid UTF-8")
            if rel not in indexed:
                report.errors.append(f"{rel}: is not listed in docs/INDEX.md")
            continue
        folder = _convention_folder(rel)
        data, fm_error = _split_front_matter(text)
        if fm_error:
            report.errors.append(f"{rel}: {fm_error}")
        elif data is not None:
            for message in _validate_front_matter(data, folder or ""):
                report.errors.append(f"{rel}: {message}")
        elif rel == ADR_TABLE_PATH:
            _table, table_errors = _adr_table(text)
            for message in table_errors:
                report.errors.append(f"{rel}: {message}")
        else:
            report.errors.append(f"{rel}: front matter is required")
        if rel not in indexed:
            report.errors.append(f"{rel}: is not listed in docs/INDEX.md")

    for row in rows:
        target = root / row.path
        if not target.is_file():
            report.errors.append(f"docs/INDEX.md: lists {row.path}, which is not a file")
            continue
        folder = _convention_folder(row.path)
        if folder is None:
            continue
        text = texts.get(row.path)
        if text is None:
            continue
        data, fm_error = _split_front_matter(text)
        if fm_error or data is None and row.path != ADR_TABLE_PATH:
            continue
        if data is not None:
            report.errors.extend(_match_yaml_row(row, data, folder))
            continue
        meta, table_errors = _adr_table(text)
        if table_errors or meta is None:
            continue
        report.errors.extend(_match_adr_row(row, meta, folder))

    report.errors = sorted(set(report.errors))
    report.notes = sorted(set(report.notes))
    return report


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    root = Path(args[0]) if args else Path(__file__).resolve().parents[1]
    report = lint(root)
    for note in report.notes:
        print(f"note: {note}")
    for error in report.errors:
        print(error)
    if report.errors:
        print(f"docs-lint: {len(report.errors)} error(s)", file=sys.stderr)
        return 1
    print("docs-lint: ok")
    return 0


def _markdown_under(docs: Path) -> list[Path]:
    return sorted(
        path
        for path in docs.rglob("*")
        if path.is_file() and path.suffix.lower() == ".md"
    )


def _convention_files(docs: Path) -> list[Path]:
    found: list[Path] = []
    for name in CONVENTION_DIRS:
        folder = docs / name
        if not folder.is_dir():
            continue
        found.extend(
            path
            for path in folder.rglob("*")
            if path.is_file() and path.suffix.lower() == ".md"
        )
    return sorted(found)


def _convention_folder(rel: str) -> str | None:
    parts = rel.split("/")
    if (
        len(parts) >= 3
        and parts[0] == "docs"
        and parts[1] in ALLOWED_TYPES
        and parts[-1].lower().endswith(".md")
    ):
        return parts[1]
    return None


def _allowlisted(rel: str, path: Path) -> bool:
    expected = LAB_ALLOWLIST.get(rel)
    if expected is None:
        return False
    return hashlib.sha256(path.read_bytes()).hexdigest() == expected


def _rel(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root).as_posix()


def _canvas_errors(docs: Path, root: Path) -> list[str]:
    errors: list[str] = []
    for path in sorted(docs.rglob("*")):
        if not path.is_file():
            continue
        if CANVAS_NEEDLE in path.read_bytes().lower():
            errors.append(f"{_rel(path, root)}: contains a private-canvas URL")
    return errors


def _link_errors(root: Path, rel: str, text: str) -> list[str]:
    visible = _INLINE_CODE.sub("", _FENCE.sub("", text))
    errors: list[str] = []
    raw_targets = _MARKDOWN_LINK.findall(visible)
    raw_targets.extend(_REF_DEF.findall(visible))
    source = root / rel
    for raw in raw_targets:
        dest = _link_target(raw)
        if dest is None:
            continue
        if dest.startswith("/"):
            errors.append(f"{rel}: link {raw!r} is absolute")
            continue
        target = (source.parent / dest).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            errors.append(f"{rel}: link {raw!r} points outside the repository")
            continue
        if not target.exists():
            errors.append(f"{rel}: link {raw!r} does not resolve")
    return errors


def _link_target(raw: str) -> str | None:
    raw = raw.strip()
    if not raw:
        return None
    if raw.startswith("<"):
        end = raw.find(">")
        raw = raw[1:end] if end != -1 else raw[1:]
    else:
        raw = raw.split()[0]
    lowered = raw.lower()
    if lowered.startswith(("#", "mailto:", "http://", "https://", "ftp://")):
        return None
    path = urllib.parse.unquote(raw.split("#", 1)[0].split("?", 1)[0])
    return path or None


def _split_front_matter(text: str) -> tuple[dict | None, str | None]:
    if text.startswith("\ufeff"):
        text = text[1:]
    if not text.startswith("---"):
        return None, None
    match = _FRONT_MATTER.match(text)
    if not match:
        return None, "starts with --- but front matter is not closed"
    try:
        loaded = yaml.safe_load(match.group(1))
    except yaml.YAMLError as exc:
        return None, f"front matter YAML is invalid ({exc.__class__.__name__})"
    except ValueError as exc:
        return None, f"front matter date is not a real calendar date ({exc})"
    if loaded is None:
        loaded = {}
    if not isinstance(loaded, dict):
        return None, "front matter must be a mapping"
    return loaded, None


def _validate_front_matter(data: dict, folder: str) -> list[str]:
    errors: list[str] = []
    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        errors.append("title must be a non-empty string")

    doc_type = data.get("type")
    if doc_type not in ALLOWED_TYPES:
        errors.append(f"type {doc_type!r} is not one of {', '.join(sorted(ALLOWED_TYPES))}")
    elif doc_type != folder:
        errors.append(f"type {doc_type!r} does not match folder {folder}")

    status = data.get("status")
    if status not in ALLOWED_STATUS:
        errors.append(
            f"status {status!r} is not one of {', '.join(sorted(ALLOWED_STATUS))}"
        )

    try:
        _as_date(data.get("date"))
    except ValueError:
        errors.append("date must be YYYY-MM-DD")

    if "source" in data and data["source"] is not None and not isinstance(data["source"], str):
        errors.append("source must be plain text")

    errors.extend(_validate_related(data))
    errors.extend(_validate_sources(data))
    return errors


def _validate_related(data: dict) -> list[str]:
    if "related" not in data or data["related"] is None:
        return []
    related = data["related"]
    if not isinstance(related, dict):
        return ["related must be a mapping"]
    unknown = sorted(set(related) - {"issues", "prs"})
    errors = [f"related has unknown keys: {', '.join(unknown)}"] if unknown else []
    for key in ("issues", "prs"):
        if key not in related:
            continue
        try:
            _int_set(related[key])
        except ValueError:
            errors.append(f"related.{key} must be a list of integers")
    return errors


def _validate_sources(data: dict) -> list[str]:
    if "sources" not in data or data["sources"] is None:
        return []
    sources = data["sources"]
    if not isinstance(sources, list):
        return ["sources must be a list"]
    errors: list[str] = []
    seen: set[str] = set()
    for index, item in enumerate(sources, start=1):
        where = f"sources[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{where} must be a mapping")
            continue
        sid = item.get("id")
        if not isinstance(sid, str) or not _SLUG.fullmatch(sid):
            errors.append(f"{where}.id must be a lowercase slug")
        elif sid in seen:
            errors.append(f"duplicate source id {sid!r}")
        else:
            seen.add(sid)
        url = item.get("url")
        if not isinstance(url, str) or not url.startswith(("https://", "http://")):
            errors.append(f"{where}.url must be an http(s) URL")
        kind = item.get("kind")
        if kind not in ALLOWED_KINDS:
            errors.append(
                f"{where}.kind {kind!r} is not one of {', '.join(sorted(ALLOWED_KINDS))}"
            )
    return errors


def _match_yaml_row(row: IndexRow, data: dict, folder: str) -> list[str]:
    errors: list[str] = []
    if row.doc_type != folder:
        errors.append(
            f"docs/INDEX.md: {row.path} type {row.doc_type!r} does not match folder {folder}"
        )
    doc_type = data.get("type")
    if row.doc_type != doc_type:
        errors.append(
            f"docs/INDEX.md: {row.path} type {row.doc_type!r} does not match front matter {doc_type!r}"
        )
    if row.status != data.get("status"):
        errors.append(
            f"docs/INDEX.md: {row.path} status {row.status!r} does not match front matter {data.get('status')!r}"
        )
    try:
        doc_date = _as_date(data.get("date"))
    except ValueError:
        doc_date = None
    if doc_date is not None and row.date != doc_date:
        errors.append(
            f"docs/INDEX.md: {row.path} date {row.date!r} does not match front matter {doc_date!r}"
        )
    if "related" in data and data["related"] is not None and isinstance(data["related"], dict):
        try:
            issues = _int_set(data["related"].get("issues", []))
            prs = _int_set(data["related"].get("prs", []))
        except ValueError:
            issues, prs = None, None
        if issues is not None and (issues != set(row.issues) or prs != set(row.prs)):
            errors.append(
                f"docs/INDEX.md: {row.path} related issues/PRs do not match front matter"
            )
    return errors


def _match_adr_row(row: IndexRow, meta: dict, folder: str) -> list[str]:
    errors: list[str] = []
    if folder != "adr" or row.doc_type != "adr":
        errors.append(
            f"docs/INDEX.md: {row.path} type {row.doc_type!r} does not match folder adr"
        )
    if row.status != meta["status"]:
        errors.append(
            f"docs/INDEX.md: {row.path} status {row.status!r} does not match "
            f"metadata table {meta['status']!r}"
        )
    if row.date != meta["date"]:
        errors.append(
            f"docs/INDEX.md: {row.path} date {row.date!r} does not match "
            f"metadata table {meta['date']!r}"
        )
    if set(row.issues) != set(meta["issues"]) or set(row.prs) != set(meta["prs"]):
        errors.append(
            f"docs/INDEX.md: {row.path} related issues/PRs do not match the metadata table"
        )
    return errors


def _adr_table(text: str) -> tuple[dict | None, list[str]]:
    """Parse the ADR metadata table. It must be the first block, after an optional title."""
    lines = text.splitlines()
    index = 0
    while index < len(lines) and not lines[index].strip():
        index += 1
    if index < len(lines) and lines[index].startswith("# ") and not lines[index].startswith("##"):
        index += 1
        while index < len(lines) and not lines[index].strip():
            index += 1
    if index >= len(lines) or not lines[index].strip().startswith("|"):
        return None, ["metadata table must be the first block"]

    table_lines: list[str] = []
    while index < len(lines) and lines[index].strip().startswith("|"):
        table_lines.append(lines[index].strip())
        index += 1

    status: str | None = None
    date: str | None = None
    related: tuple[set[int], set[int]] | None = None
    saw_status = saw_date = saw_related = False
    errors: list[str] = []
    for line in table_lines:
        cells = _split_row(line)
        if len(cells) < 2 or _is_separator(cells):
            continue
        key = _plain(cells[0]).lower()
        if key == "status":
            saw_status = True
            status = _exact_status(cells[1])
            if status is None:
                errors.append(
                    f"metadata table status {_plain(cells[1])!r} is not an exact status word"
                )
        elif key == "date":
            saw_date = True
            date = _exact_date(cells[1])
            if date is None:
                errors.append("metadata table Date row must be an exact YYYY-MM-DD")
        elif key == "related":
            saw_related = True
            try:
                issues, prs = _parse_related_cell(cells[1])
            except ValueError as exc:
                errors.append(f"metadata table related is invalid ({exc})")
                related = (set(), set())
            else:
                related = (issues, prs)
    if not saw_status:
        errors.append("metadata table is missing a Status row")
    if not saw_date:
        errors.append("metadata table is missing a Date row")
    if not saw_related:
        errors.append("metadata table is missing a Related row")
    if errors or status is None or date is None or related is None:
        return None, errors
    return {
        "status": status,
        "date": date,
        "issues": related[0],
        "prs": related[1],
    }, []


def _parse_index(text: str, index_path: Path, root: Path) -> tuple[list[IndexRow], list[str]]:
    errors: list[str] = []
    rows: list[IndexRow] = []
    header: list[str] | None = None
    seen: set[str] = set()
    for line_no, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = _split_row(stripped)
        if header is None:
            if cells and _plain(cells[0]).lower() == "path":
                header = [_plain(cell).lower() for cell in cells]
            continue
        if _is_separator(cells):
            continue
        try:
            row = _index_row(cells, header, index_path, root)
        except ValueError as exc:
            errors.append(f"docs/INDEX.md:{line_no}: {exc}")
            continue
        if row.path in seen:
            errors.append(f"docs/INDEX.md:{line_no}: duplicate path {row.path}")
            continue
        seen.add(row.path)
        rows.append(row)
    if header is None:
        errors.append("docs/INDEX.md: no table with columns Path, Type, Status, Date")
        return [], errors
    for name in ("path", "type", "status", "date"):
        if not any(cell == name or cell.startswith(name) for cell in header):
            errors.append(f"docs/INDEX.md: table is missing a {name} column")
    if not any("related" in cell for cell in header):
        errors.append("docs/INDEX.md: table is missing a related column")
    return rows, errors


def _index_row(cells: list[str], header: list[str], index_path: Path, root: Path) -> IndexRow:
    def take(name: str) -> str:
        for index, label in enumerate(header):
            if label == name or (name == "related" and "related" in label):
                return cells[index] if index < len(cells) else ""
        raise ValueError(f"table is missing a {name} column")

    path = _path_from_cell(take("path"), index_path, root)
    doc_type = _plain(take("type")).lower()
    if not path or not doc_type:
        raise ValueError("path and type are required")
    issues, prs = _parse_related_cell(take("related"))
    return IndexRow(
        path=path,
        doc_type=doc_type,
        status=_normalize_status(take("status")),
        date=_normalize_date(take("date")),
        issues=frozenset(issues),
        prs=frozenset(prs),
    )


def _path_from_cell(cell: str, index_path: Path, root: Path) -> str:
    match = re.search(r"\[[^\]]*\]\(([^)]+)\)", cell)
    if match:
        dest = match.group(1).strip().split()[0]
        if dest.startswith("<") and dest.endswith(">"):
            dest = dest[1:-1]
        dest = urllib.parse.unquote(dest.split("#", 1)[0].split("?", 1)[0])
        if dest.lower().startswith(("http://", "https://")):
            raise ValueError("index path must be a file in the repository")
        if dest.startswith("docs/") and ".." not in Path(dest).parts:
            return dest
        resolved = (index_path.parent / dest).resolve()
        try:
            return resolved.relative_to(root.resolve()).as_posix()
        except ValueError as exc:
            raise ValueError("index path points outside the repository") from exc
    plain = _plain(cell)
    if ".." in Path(plain).parts:
        raise ValueError("index path must stay inside the repository")
    return plain


def _parse_related_cell(cell: str) -> tuple[set[int], set[int]]:
    text = cell.strip()
    if _plain(text).lower() in BLANK:
        return set(), set()
    issues: set[int] = set()
    prs: set[int] = set()
    unlabeled: list[str] = []
    for part in text.split(";"):
        lowered = part.lower()
        numbers = {int(number) for number in re.findall(r"\d+", part)}
        if re.search(r"\bissues?\b", lowered):
            issues |= numbers
        elif re.search(r"\bprs?\b", lowered) or re.search(r"\bpull requests?\b", lowered):
            prs |= numbers
        elif numbers:
            unlabeled.append(part.strip())
    if unlabeled:
        raise ValueError("related cell has numbers that are not labelled issues or PRs")
    return issues, prs


def _split_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def _is_separator(cells: list[str]) -> bool:
    body = [cell for cell in cells if cell != ""]
    return bool(body) and all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in body)


def _plain(value: str) -> str:
    return value.replace("*", "").replace("`", "").strip()


def _exact_status(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = _plain(value)
    if cleaned.lower() in BLANK:
        return None
    lowered = cleaned.lower()
    if lowered in ALLOWED_STATUS:
        return lowered
    return None


def _normalize_status(value: str | None) -> str | None:
    return _exact_status(value)


def _exact_date(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = _plain(value)
    if not _DATE.fullmatch(cleaned):
        return None
    try:
        datetime.date.fromisoformat(cleaned)
    except ValueError:
        return None
    return cleaned


def _normalize_date(value: str | None) -> str | None:
    return _exact_date(value)


def _as_date(value: object) -> str:
    if isinstance(value, datetime.datetime):
        raise ValueError
    if isinstance(value, datetime.date):
        return value.isoformat()
    if isinstance(value, str) and _DATE.fullmatch(value):
        datetime.date.fromisoformat(value)
        return value
    raise ValueError


def _int_set(value: object) -> set[int]:
    if value is None:
        return set()
    if not isinstance(value, list):
        raise ValueError
    numbers: set[int] = set()
    for item in value:
        if isinstance(item, bool) or not isinstance(item, int):
            raise ValueError
        numbers.add(item)
    return numbers


if __name__ == "__main__":
    sys.exit(main())
