"""The read API: a WSGI application over one build's database file.

Every answer has the same envelope: the data, the build it came from, where the data comes from and under
which licence, which class of statement it is, and what the reader should know before using it. A client
cannot ask for any of that to be left out.

The application holds no state between requests and writes nothing, so it can run in as many processes and
on as many machines as the load needs. An answer depends only on the request and the build, and says so with
an ETag, so a cache in front of it can serve it for as long as the build is current.

A route is one entry in ``ROUTES``. A new value case adds its tables in a step and its routes here.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import sys
import threading
import traceback
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any
from pathlib import Path
from urllib.parse import parse_qs, unquote

from . import VERSION
from .store import manifest_of, open_readonly

MAX_LIMIT = 200
DEFAULT_LIMIT = 50
REFERENCE_TYPES = ("HENVISER_TIL", "HJEMLER", "ENDRER", "OPPHEVER")
NOT_LEGAL_ADVICE = "This is data read from open sources by a program. It is not legal advice, and it is not a statement of what the law is."
CURRENT_LAW_ONLY = ("Only laws and central regulations in force are covered, as Lovdata's packs had them on the date in build.law_data_as_of. "
                    "A document that is not in the packs is not thereby repealed.")
REFERENCES_COVER = ("References are those the documents themselves state: links and header fields in the source, and citations read from its text. "
                    "Circulars, court decisions and preparatory works are not covered.")
SHARED_NUMBER = "A section number is not unique within a document: a part or annex may start again at § 1."


class ApiError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status, self.message = status, message


@dataclass(frozen=True)
class Param:
    name: str
    description: str
    required: bool = False


@dataclass(frozen=True)
class Route:
    path: str  # "/v1/sections/{id}/referred-by"
    summary: str
    handler: Callable[["Request"], "Answer"]
    params: tuple[Param, ...] = ()
    tables: tuple[str, ...] = ()

    @property
    def pattern(self) -> re.Pattern[str]:
        return re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", self.path) + "/?$")


@dataclass
class Answer:
    data: Any
    tables: tuple[str, ...]
    statements: Mapping[str, Any] | None = None
    caveats: tuple[str, ...] = ()
    page: Mapping[str, Any] | None = None


class Request:
    def __init__(self, db: sqlite3.Connection, path_args: Mapping[str, str], query: Mapping[str, list[str]], route: Route) -> None:
        self.db, self.path_args, self.query, self.route = db, path_args, query, route
        unknown = set(query) - {p.name for p in route.params}
        if unknown:
            raise ApiError(400, f"unknown parameter: {', '.join(sorted(unknown))}")
        for param in route.params:
            if param.required and not self.get(param.name):
                raise ApiError(400, f"parameter {param.name!r} is required")

    def get(self, name: str) -> str | None:
        values = self.query.get(name)
        return values[0] if values and values[0] != "" else None

    @property
    def limit(self) -> int:
        raw = self.get("limit")
        if raw is None:
            return DEFAULT_LIMIT
        if not raw.isdigit() or not 1 <= int(raw) <= MAX_LIMIT:
            raise ApiError(400, f"limit must be a whole number from 1 to {MAX_LIMIT}")
        return int(raw)

    def rows(self, sql: str, args: Iterable[Any] = ()) -> list[dict[str, Any]]:
        return [dict(row) for row in self.db.execute(sql, tuple(args))]

    def one(self, table: str, key: str) -> dict[str, Any]:
        found = self.rows(f'SELECT * FROM "{table}" WHERE id = ?', (key,))
        if not found:
            raise ApiError(404, f"no {table} has the id {key!r} in this build")
        return found[0]

    def page(self, sql: str, args: list[Any], *, key: str = "id") -> tuple[list[dict[str, Any]], dict[str, Any]]:
        """Rows after the cursor in key order, and where the next page starts. ``sql`` must end in a WHERE clause."""
        after = self.get("after")
        if after is not None:
            sql += f' AND "{key}" > ?'
            args = [*args, after]
        found = self.rows(f'{sql} ORDER BY "{key}" LIMIT ?', [*args, self.limit + 1])
        more = len(found) > self.limit
        found = found[: self.limit]
        return found, {"limit": self.limit, "next_after": found[-1][key] if more and found else None}


PAGING = (Param("limit", f"rows per page, 1 to {MAX_LIMIT}; {DEFAULT_LIMIT} when not given"),
          Param("after", "the page.next_after of the answer before, to get the next page"))
ASSERTED = {"link_class": "asserted", "review_status": None,
            "meaning": "stated by the source itself; evidence on each row says what in the source it was read from"}
SECTION_FIELDS = 'id, document_id, chapter_id, number, number_first, number_last, title, status, source_anchor, referred_by'


def _reference_type(request: Request) -> str | None:
    kind = request.get("type")
    if kind is not None and kind not in REFERENCE_TYPES:
        raise ApiError(400, f"type must be one of {', '.join(REFERENCE_TYPES)}")
    return kind


def build_info(request: Request) -> Answer:
    manifest = manifest_of(request.db)
    return Answer({"build_id": manifest["build_id"], "code_version": manifest["code_version"], "api_version": VERSION,
                   "inputs": manifest["inputs"], "checks": manifest["checks"], "notes": manifest["notes"],
                   "tables": [{k: t[k] for k in ("table", "rows", "sha256", "description", "sources")} for t in manifest["tables"]]},
                  tables=tuple(t["table"] for t in manifest["tables"]))


def documents(request: Request) -> Answer:
    sql, args = 'SELECT * FROM "document" WHERE 1 = 1', []
    if kind := request.get("kind"):
        if kind not in ("law", "forskrift"):
            raise ApiError(400, "kind must be law or forskrift")
        sql, args = sql + " AND kind = ?", [kind]
    if lov_id := request.get("lov_id"):
        sql, args = sql + " AND lov_id = ?", [*args, lov_id]
    rows, page = request.page(sql, args)
    return Answer(rows, ("document",), caveats=(CURRENT_LAW_ONLY,), page=page)


def document(request: Request) -> Answer:
    return Answer(request.one("document", request.path_args["id"]), ("document",), caveats=(CURRENT_LAW_ONLY,))


def document_sections(request: Request) -> Answer:
    request.one("document", request.path_args["id"])
    rows, page = request.page(f'SELECT {SECTION_FIELDS} FROM "section" WHERE document_id = ?', [request.path_args["id"]])
    return Answer(rows, ("section",), caveats=(SHARED_NUMBER,), page=page)


def section(request: Request) -> Answer:
    row = request.one("section", request.path_args["id"])
    row["document"] = request.one("document", row["document_id"])
    chain, chapter_id = [], row["chapter_id"]
    while chapter_id and len(chain) < 12:
        chapter = request.rows('SELECT * FROM "chapter" WHERE id = ?', (chapter_id,))
        if not chapter:
            break
        chain.append(chapter[0])
        chapter_id = chapter[0]["parent_chapter_id"]
    row["chapters"] = chain
    return Answer(row, ("section", "document", "chapter"), caveats=(NOT_LEGAL_ADVICE, CURRENT_LAW_ONLY))


def lookup(request: Request) -> Answer:
    rows = request.rows(f'SELECT {SECTION_FIELDS} FROM "section" WHERE document_id = ? AND number = ? ORDER BY id',
                        (request.get("document"), request.get("number")))
    return Answer(rows, ("section",), caveats=(SHARED_NUMBER,) if len(rows) > 1 else ())


def _references(request: Request, where: str, key: str, tables: tuple[str, ...]) -> Answer:
    sql, args = f'SELECT * FROM "reference" WHERE {where} = ?', [key]
    if kind := _reference_type(request):
        sql, args = sql + " AND type = ?", [*args, kind]
    rows, page = request.page(sql, args)
    counts = request.rows(f'SELECT type, COUNT(*) AS n FROM "reference" WHERE {where} = ? GROUP BY type ORDER BY type', (key,))
    page["total_by_type"] = {c["type"]: c["n"] for c in counts}
    return Answer(rows, tables, statements=ASSERTED, caveats=(REFERENCES_COVER, CURRENT_LAW_ONLY), page=page)


def section_referred_by(request: Request) -> Answer:
    request.one("section", request.path_args["id"])
    return _references(request, "to_id", request.path_args["id"], ("reference",))


def section_refers_to(request: Request) -> Answer:
    request.one("section", request.path_args["id"])
    return _references(request, "from_section_id", request.path_args["id"], ("reference",))


def document_referred_by(request: Request) -> Answer:
    """References that land on the document or on any section of it."""
    request.one("document", request.path_args["id"])
    return _references(request, "to_document_id", request.path_args["id"], ("reference",))


def search(request: Request) -> Answer:
    query = request.get("q") or ""
    # A word is letters and digits, as the index has them. Signs such as § are not words and are not searched for.
    words = re.findall(r"\w+(?:-\w+)*\*?", query, re.UNICODE)
    if not words:
        raise ApiError(400, "q must hold at least one word")
    # Each word is quoted, so nothing the reader types is read as a search operator; a trailing * finds by beginning.
    match = " ".join(f'"{w.rstrip("*")}"*' if w.endswith("*") else f'"{w}"' for w in words[:12])
    notes = []
    if "§" in query:
        notes.append("The sign § is not searched for, and a number is found wherever it stands in the text. "
                     "To find a section by its number use /v1/lookup with the document and the number.")
    table = request.get("in") or "section"
    if table not in ("section", "document"):
        raise ApiError(400, "in must be section or document")
    fields = SECTION_FIELDS if table == "section" else "id, kind, lov_id, title, short_title, eli"
    column = 1 if table == "section" else 0
    rows = request.rows(
        f'SELECT {", ".join("t." + f.strip() for f in fields.split(","))}, '
        f"snippet({table}_fts, {column}, '[', ']', ' … ', 24) AS snippet FROM {table}_fts "
        f'JOIN "{table}" AS t ON t.rowid = {table}_fts.rowid WHERE {table}_fts MATCH ? ORDER BY bm25({table}_fts), t.id LIMIT ?',
        (match, request.limit))
    return Answer(rows, (table,), caveats=("Word search: a word is found as written, or by its beginning with * at the end. "
                                           "It does not know that two words mean the same. A hit is a record with words from the source, never a written answer.",
                                           *notes, CURRENT_LAW_ONLY))


ROUTES: tuple[Route, ...] = (
    Route("/v1/build", "The build this server answers from: inputs, checks and tables", build_info),
    Route("/v1/documents", "Laws and regulations", documents,
          (Param("kind", "law or forskrift"), Param("lov_id", "date and number, YYYY-MM-DD-N"), *PAGING), ("document",)),
    Route("/v1/documents/{id}", "One law or regulation", document, (), ("document",)),
    Route("/v1/documents/{id}/sections", "The sections of a document", document_sections, PAGING, ("section",)),
    Route("/v1/documents/{id}/referred-by", "References that land on a document or on any of its sections", document_referred_by,
          (Param("type", "one of " + ", ".join(REFERENCE_TYPES)), *PAGING), ("reference",)),
    Route("/v1/sections/{id}", "One section with its text, its document and the headings above it", section, (), ("section",)),
    Route("/v1/sections/{id}/referred-by", "What refers to a section (value case 1)", section_referred_by,
          (Param("type", "one of " + ", ".join(REFERENCE_TYPES)), *PAGING), ("reference",)),
    Route("/v1/sections/{id}/refers-to", "What a section refers to", section_refers_to,
          (Param("type", "one of " + ", ".join(REFERENCE_TYPES)), *PAGING), ("reference",)),
    Route("/v1/lookup", "Sections of a document by number; may be more than one", lookup,
          (Param("document", "document id", True), Param("number", "section number as in the field number", True)), ("section",)),
    Route("/v1/search", "Word search in section text or document titles (value case 12, first step)", search,
          (Param("q", "words to find", True), Param("in", "section (default) or document"), Param("limit", f"1 to {MAX_LIMIT}")), ("section", "document")),
)


def openapi() -> dict[str, Any]:
    paths: dict[str, Any] = {}
    for route in ROUTES:
        parameters = [{"name": name, "in": "path", "required": True, "schema": {"type": "string"}} for name in re.findall(r"\{(\w+)\}", route.path)]
        parameters += [{"name": p.name, "in": "query", "required": p.required, "description": p.description, "schema": {"type": "string"}}
                       for p in route.params]
        paths[route.path] = {"get": {"summary": route.summary, "parameters": parameters,
                                     "responses": {"200": {"description": "The envelope", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Envelope"}}}},
                                                   "400": {"description": "The request is wrong; error.message says how"},
                                                   "404": {"description": "No such record in this build"}}}}
    envelope = {"type": "object", "required": ["data", "build", "provenance", "statements", "caveats"], "properties": {
        "data": {}, "page": {"type": "object"},
        "build": {"type": "object", "properties": {"id": {"type": "string"}, "law_data_as_of": {"type": "object"}}},
        "provenance": {"type": "array", "items": {"type": "object", "properties": {
            "source": {"type": "string"}, "licence": {"type": "string"}, "licence_verified": {"type": "boolean"},
            "attribution": {"type": "string"}, "as_of": {"type": "string"}, "retrieved_at": {"type": "string"}}}},
        "statements": {"type": "object", "properties": {"link_class": {"type": "string"}, "review_status": {"type": "string"}}},
        "caveats": {"type": "array", "items": {"type": "string"}}}}
    return {"openapi": "3.0.3", "info": {"title": "Open Governance Lab read API", "version": VERSION,
                                         "description": "Read-only. Every answer names its build and its sources."},
            "paths": paths, "components": {"schemas": {"Envelope": envelope}}}


class Api:
    """WSGI application over one database file.

    It can be called from many threads and run in many processes. Each thread opens its own read-only connection
    to the file the first time it answers; a connection is never used by two threads.
    """

    def __init__(self, database: Path) -> None:
        self.database = Path(database)
        self._local = threading.local()
        self.manifest = manifest_of(self.db)
        self.inputs = {i["name"]: i for i in self.manifest["inputs"]}
        self.sources = {t["table"]: t["sources"] for t in self.manifest["tables"]}
        self.routes = [(route.pattern, route) for route in ROUTES]

    @property
    def db(self) -> sqlite3.Connection:
        connection = getattr(self._local, "connection", None)
        if connection is None:
            connection = self._local.connection = open_readonly(self.database)
        return connection

    def envelope(self, answer: Answer) -> dict[str, Any]:
        names = sorted({name for table in answer.tables for name in self.sources.get(table, ())})
        body: dict[str, Any] = {
            "data": answer.data,
            "build": {"id": self.manifest["build_id"], "law_data_as_of": (self.manifest["notes"].get("law_graph") or {}).get("pack_dates")},
            "provenance": [{k: self.inputs[n].get(k) for k in ("source", "licence", "licence_verified", "attribution", "as_of", "retrieved_at")}
                           for n in names],
            "statements": dict(answer.statements) if answer.statements else {"link_class": None, "review_status": None},
            "caveats": list(answer.caveats),
        }
        if answer.page is not None:
            body["page"] = dict(answer.page)
        return body

    def answer(self, method: str, path: str, query_string: str) -> tuple[int, dict[str, Any]]:
        if method not in ("GET", "HEAD"):
            return 405, {"error": {"status": 405, "message": "this API only answers GET"}}
        if path.rstrip("/") == "/v1/openapi.json":
            return 200, openapi()
        try:
            for pattern, route in self.routes:
                found = pattern.match(path)
                if found:
                    args = {k: unquote(v) for k, v in found.groupdict().items()}
                    return 200, self.envelope(route.handler(Request(self.db, args, parse_qs(query_string, keep_blank_values=True), route)))
            raise ApiError(404, f"no route {path!r}; see /v1/openapi.json")
        except ApiError as error:
            return error.status, {"error": {"status": error.status, "message": error.message}, "build": {"id": self.manifest["build_id"]}}
        except Exception:  # a fault of ours: say so in one sentence, guess nothing, and leave the trace for the operator
            traceback.print_exc(file=sys.stderr)
            return 500, {"error": {"status": 500, "message": "the server failed to answer this request; no answer is given"},
                         "build": {"id": self.manifest["build_id"]}}

    def __call__(self, environ: Mapping[str, Any], start_response: Callable[..., Any]) -> list[bytes]:
        status, body = self.answer(environ.get("REQUEST_METHOD", "GET"), environ.get("PATH_INFO", "/"), environ.get("QUERY_STRING", ""))
        payload = json.dumps(body, ensure_ascii=False, sort_keys=True).encode("utf-8")
        etag = '"' + hashlib.sha256(payload).hexdigest()[:32] + '"'
        reasons = {200: "OK", 304: "Not Modified", 400: "Bad Request", 404: "Not Found", 405: "Method Not Allowed", 500: "Internal Server Error"}
        headers = [("Content-Type", "application/json; charset=utf-8"), ("ETag", etag), ("X-Build-Id", self.manifest["build_id"]),
                   ("Access-Control-Allow-Origin", "*"),
                   # The answer cannot change while this build is served, so a cache in front may keep it.
                   ("Cache-Control", "public, max-age=300" if status == 200 else "no-store")]
        if status == 200 and environ.get("HTTP_IF_NONE_MATCH") == etag:
            start_response("304 Not Modified", headers)
            return [b""]
        headers.append(("Content-Length", str(len(payload))))
        start_response(f"{status} {reasons.get(status, 'Error')}", headers)
        return [b"" if environ.get("REQUEST_METHOD") == "HEAD" else payload]
