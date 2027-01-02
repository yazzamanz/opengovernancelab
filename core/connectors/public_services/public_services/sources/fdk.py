"""Norway: Digdir's Felles datakatalog (FDK), read over SPARQL (issue #6).

Pass-through source: the catalogue already holds CPSV-AP-NO triples, so the
connector copies them unchanged.
"""

from __future__ import annotations

import json
import re
import urllib.parse
from collections.abc import Mapping
from functools import lru_cache
from importlib import resources
from typing import Any, Callable

from ogl_ontology.ids.legal import InvalidLegalId, law_graph_id, normalise_lov_id

from .. import vocab as v
from ..http import HttpConfig, SourceError, get_json
from ..model import Row, SourceProfile, Term, sha256_of

ENDPOINT = "https://sparql.fellesdatakatalog.digdir.no"  # answers a query only; opened without one it says 404
SOURCE_PAGE = "https://data.norge.no/nb/datasets/1c1bea60-90de-3f52-9b2f-0329386a1013"  # the dataset, for a reader
CATALOGUE_PAGE = "https://data.norge.no/nb/services/{id}"  # the page about one service; opened on 2026-12-19
_CATALOGUE_ID_RE = re.compile(r"^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$")
PAGE_SIZE = 5000

# Document URLs (lovdata.no/dokument/NL/lov/1997-06-13-44/§8-2), short URLs
# (lovdata.no/lov/1997-06-13-44) and ELI URLs (lovdata.no/eli/lov/1997/06/13/44).
_DOC_RE = re.compile(
    r"^https?://(?:www\.)?lovdata\.no/(?:dokument/(?P<base>[A-Z]+)/)?(?P<kind>lov|forskrift)/"
    r"(?P<date>\d{4}-\d{2}-\d{2})(?:-(?P<num>\d+))?(?P<rest>.*)$"
)
_ELI_RE = re.compile(
    r"^https?://(?:www\.)?lovdata\.no/eli/(?P<kind>lov|forskrift)/"
    r"(?P<y>\d{4})/(?P<m>\d{2})/(?P<d>\d{2})/(?P<num>\d+)(?P<rest>.*)$"
)
_BASES = {"lov": "NL", "forskrift": "SF"}
_IRI_SAFE = ":/?#[]@!$&'()*+,;=%~-._"


@lru_cache(maxsize=1)
def current_laws() -> dict[str, Any]:
    """Laws in Lovdata's "gjeldende lover" pack: ``lov_id -> ELI`` plus pack details.

    Built from the pack's own document headers by ``lab/build_law_reference.py``.
    """
    text = resources.files("public_services").joinpath("reference/no_current_laws.json").read_text("utf-8")
    return json.loads(text)


def parse_lovdata_url(url: str, laws: Mapping[str, str | None] | None = None) -> dict[str, Any]:
    """Normalise a Lovdata URL that a source already states. Nothing is inferred.

    ``laws`` is ``lov_id -> ELI`` from Lovdata's pack (``ogl_ontology.ids.pack.laws_of_pack``) when the caller has it. Without
    it the laws are those of the list shipped with the connector, which is from one day (issue #1589).

    * ``lovdata_doc`` / ``lov_id`` / ``section_raw`` are read from the URL.
    * ``in_current_laws`` says whether the law is in Lovdata's current-laws pack
      (``None`` for anything that is not a law, such as a regulation).
    * ``target_eli`` is the ELI that Lovdata itself publishes for that law, looked
      up in the pack. It is **not** computed from the date: Lovdata's ELIs are not
      a fixed rewrite of the law id (141 of 752 use a zero-padded number), so a
      computed ELI would be wrong for those. Unknown stays ``None``.
    * ``law_graph_id`` is the law graph's node id, made by ``ogl_ontology.ids``.

    A law without a number has two spellings: Lovdata's document id leaves the
    number out (``1814-05-17``) and its ELI writes ``0``. ``lov_id`` is always
    the first, ``law_graph_id`` always the second (``law:1814-05-17-0``). An
    address whose date is no date names no document and is left unparsed.
    """
    decoded = urllib.parse.unquote(url)
    empty = {
        "lovdata_doc": None,
        "lov_id": None,
        "section_raw": None,
        "granularity": "unparsed",
        "in_current_laws": None,
        "target_eli": None,
        "law_graph_id": None,
    }
    match = _DOC_RE.match(decoded)
    if match:
        kind, date, num = match["kind"], match["date"], match["num"]
        base = match["base"] or _BASES[kind]
    else:
        match = _ELI_RE.match(decoded)
        if not match:
            return empty
        kind, num = match["kind"], match["num"]
        date, base = f"{match['y']}-{match['m']}-{match['d']}", _BASES[kind]
    try:
        doc_id = normalise_lov_id(f"{date}-{num}" if num else date)
    except InvalidLegalId:
        return empty
    rest = match["rest"]
    section = rest.split("§", 1)[1].strip() if "§" in rest else ""
    result = dict(empty, lovdata_doc=f"{base}/{kind}/{doc_id}", section_raw=section or None)
    result["granularity"] = "section" if section else ("law" if kind == "lov" else "regulation")
    if kind == "lov":
        laws = current_laws()["laws"] if laws is None else laws
        result["lov_id"] = doc_id
        result["in_current_laws"] = doc_id in laws
        result["target_eli"] = laws.get(doc_id)
        result["law_graph_id"] = law_graph_id(doc_id)
    return result


PROFILE = SourceProfile(
    key="fdk",
    jurisdiction="NO",
    source_url=ENDPOINT,
    source_page=SOURCE_PAGE,
    export_mode="passthrough",
    service_types=(v.CPSV_PUBLIC_SERVICE,),
    id_sources={"platform.altinn.no": "altinn", "data.brreg.no": "brreg"},
    authority_id_pattern=r"/organizations/(\d{9})$",
    authority_id_scheme="no-orgnr",
    require_authority_id=True,
    legal_url_parser=parse_lovdata_url,
    legal_url_parser_name="lovdata",
    # Publisher pages checked 18 December 2026. The service-description dataset
    # states CC0; the parent catalogue does not. Verified stays false until
    # Digdir confirms the claim in writing.
    licence_claimed="CC0-1.0",
    licence_verified=False,
    licence_evidence=(
        "https://data.norge.no/nb/datasets/1c1bea60-90de-3f52-9b2f-0329386a1013 "
        "(Tjenestebeskrivelser på data.norge.no; Lisens: Creative Commons CC0 1.0 Universal; "
        "dct:license http://publications.europa.eu/resource/authority/licence/CC0). "
        "Parent dataset Felles datakatalog "
        "https://data.norge.no/nb/datasets/134eae07-31bb-3449-8c58-55c8829bd787 "
        "says Lisens: Ikke oppgitt. "
        "written confirmation requested from Digdir / DVV"
    ),
    attribution="Digitaliseringsdirektoratet, Felles datakatalog (data.norge.no)",
)

_PREFIXES = "PREFIX cpsv: <http://purl.org/vocab/cpsv#>\n"
_LINKS = " ".join(f"<{p}>" for p in v.LINK_PREDICATES)
_EVENT_LINKS = " ".join(f"<{p}>" for p in v.EVENT_TO_SERVICE_PREDICATES)

COUNT_QUERY = _PREFIXES + "SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE { ?s a cpsv:PublicService }"

# Asked of the endpoint itself: how many linked records does it describe? Compared
# with what was downloaded, so that a failed or partial "linked" download cannot
# pass as "the source has no data about these records".
LINKED_COUNT_QUERY = (
    _PREFIXES
    + "SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE { ?svc a cpsv:PublicService ; ?link ?s . "
    + f"VALUES ?link {{ {_LINKS} }} ?s ?p ?o }}"
)

# DISTINCT because the endpoint's default graph is a union and repeats triples.
QUERIES = {
    # the services themselves
    "services": _PREFIXES
    + "SELECT DISTINCT ?s ?p ?o WHERE { ?s a cpsv:PublicService ; ?p ?o }\nORDER BY ?s ?p ?o",
    # records a service points to: authority, contact point, rule, legal resource, concepts
    "linked": _PREFIXES
    + "SELECT DISTINCT ?s ?p ?o WHERE { ?svc a cpsv:PublicService ; ?link ?s . "
    + f"VALUES ?link {{ {_LINKS} }} ?s ?p ?o }}\nORDER BY ?s ?p ?o",
    # events that point at a service (the link is stated on the event side)
    "events": _PREFIXES
    + "SELECT DISTINCT ?s ?p ?o WHERE { ?svc a cpsv:PublicService . ?s ?link ?svc . "
    + f"VALUES ?link {{ {_EVENT_LINKS} }} ?s ?p ?o }}\nORDER BY ?s ?p ?o",
    # legal resources reached through a rule
    "legal": _PREFIXES
    + "SELECT DISTINCT ?s ?p ?o WHERE { ?svc a cpsv:PublicService ; cpsv:follows ?rule . "
    + "?rule cpsv:implements ?s . ?s ?p ?o }\nORDER BY ?s ?p ?o",
}
# The catalogue's own record of each service carries the id its page on data.norge.no is built from. This is
# asked apart from QUERIES: it adds a link for readers and no triple to the export.
CATALOGUE_RECORD_QUERY = (
    _PREFIXES
    + "PREFIX foaf: <http://xmlns.com/foaf/0.1/>\nPREFIX dct: <http://purl.org/dc/terms/>\n"
    + "SELECT DISTINCT ?s ?id WHERE { ?s a cpsv:PublicService . ?record foaf:primaryTopic ?s ; dct:identifier ?id }"
    + "\nORDER BY ?s ?id"
)
QUERY_SHA256 = sha256_of(*(QUERIES[name] for name in sorted(QUERIES)))

Fetcher = Callable[[str], Any]


def http_fetcher(endpoint: str = ENDPOINT, config: HttpConfig = HttpConfig()) -> Fetcher:
    """Return a function that runs one SPARQL query, with retries, and returns the JSON result."""

    def run(query: str) -> Any:
        url = endpoint + "?" + urllib.parse.urlencode({"query": query})
        return get_json(url, accept="application/sparql-results+json", config=config)

    return run


def _bindings(result: Any, variables: tuple[str, ...]) -> list[dict[str, Any]]:
    """Bindings of a SPARQL JSON result, checked for shape before use."""
    try:
        bindings = result["results"]["bindings"]
    except (KeyError, TypeError) as error:
        raise SourceError("SPARQL answer has no results.bindings") from error
    if not isinstance(bindings, list):
        raise SourceError("SPARQL results.bindings is not a list")
    for binding in bindings:
        for name in variables:
            term = binding.get(name) if isinstance(binding, dict) else None
            if not isinstance(term, dict) or not isinstance(term.get("value"), str) or "type" not in term:
                raise SourceError(f"SPARQL binding without a usable ?{name}: {str(binding)[:200]}")
    return bindings


def _term(binding: dict[str, Any]) -> Term:
    kind = binding["type"]
    if kind == "uri":
        return Term("uri", binding["value"])
    if kind == "bnode":
        return Term("bnode", binding["value"])
    if kind not in ("literal", "typed-literal"):
        raise SourceError(f"SPARQL term of unknown type {kind!r}")
    return Term("literal", binding["value"], binding.get("xml:lang"), binding.get("datatype"))


def _subject(binding: dict[str, Any]) -> str:
    if binding["type"] not in ("uri", "bnode"):
        raise SourceError(f"SPARQL subject is a {binding['type']}, not a resource")
    return binding["value"] if binding["type"] == "uri" else "_:" + binding["value"]


def _count(fetch: Fetcher, query: str) -> int:
    bindings = _bindings(fetch(query), ("n",))
    if len(bindings) != 1 or not bindings[0]["n"]["value"].isdigit():
        raise SourceError("SPARQL count query did not return one whole number")
    return int(bindings[0]["n"]["value"])


def fetch_count(fetch: Fetcher) -> int:
    """Number of distinct public services the endpoint reports right now."""
    return _count(fetch, COUNT_QUERY)


def fetch_linked_count(fetch: Fetcher) -> int:
    """Number of linked records the endpoint itself says it describes."""
    return _count(fetch, LINKED_COUNT_QUERY)


def linked_records_in(rows: list[Row]) -> int:
    """Number of linked records (targets of a link from a service) that the rows describe."""
    subjects = {s for s, _, _ in rows}
    services = {s for s, p, o in rows if p == v.RDF_TYPE and o.value == v.CPSV_PUBLIC_SERVICE}
    links = set(v.LINK_PREDICATES)
    targets = set()
    for s, p, o in rows:
        if s in services and p in links and o.kind != "literal":
            targets.add(o.value if o.kind == "uri" else "_:" + o.value.removeprefix("_:"))
    return len(targets & subjects)


def fetch_rows(fetch: Fetcher, page_size: int = PAGE_SIZE) -> list[Row]:
    """All distinct triples for services and the records they link to, page by page."""
    seen: set[Row] = set()
    for name in sorted(QUERIES):
        offset = 0
        while True:
            page = fetch(f"{QUERIES[name]}\nLIMIT {page_size} OFFSET {offset}")
            bindings = _bindings(page, ("s", "p", "o"))
            for b in bindings:
                seen.add((_subject(b["s"]), b["p"]["value"], _term(b["o"])))
            if len(bindings) < page_size:
                break
            offset += page_size
    return sorted(seen, key=lambda r: (r[0], r[1], r[2].kind, r[2].value, r[2].lang or "", r[2].datatype or ""))


def fetch_catalogue_pages(fetch: Fetcher, page_size: int = PAGE_SIZE) -> dict[str, str]:
    """Service URI to the page about the service on data.norge.no.

    A service is left out when the catalogue gives it no record id, more than one, or one that is not shaped
    like the ids the pages use. Nothing is guessed from the service URI.
    """
    ids: dict[str, set[str]] = {}
    offset = 0
    while True:
        bindings = _bindings(fetch(f"{CATALOGUE_RECORD_QUERY}\nLIMIT {page_size} OFFSET {offset}"), ("s", "id"))
        for b in bindings:
            ids.setdefault(_subject(b["s"]), set()).add(b["id"]["value"])
        if len(bindings) < page_size:
            break
        offset += page_size
    return {service: CATALOGUE_PAGE.format(id=next(iter(found))) for service, found in sorted(ids.items())
            if len(found) == 1 and _CATALOGUE_ID_RE.match(next(iter(found)))}


def node_types(fetch: Fetcher, nodes: set[str], max_query_chars: int = 3000) -> dict[str, set[str]]:
    """What the endpoint holds about these IRIs: ``IRI -> its rdf:types``.

    An IRI the endpoint has no triple about is left out. The endpoint takes
    queries in the address, so they are kept short.
    """
    found: dict[str, set[str]] = {}
    batch: list[str] = []

    def ask() -> None:
        if batch:
            query = (
                f"SELECT DISTINCT ?s ?t WHERE {{ VALUES ?s {{ {' '.join(batch)} }} ?s ?p ?o "
                "OPTIONAL { ?s a ?t } }"
            )
            for b in _bindings(fetch(query), ("s",)):
                types = found.setdefault(b["s"]["value"], set())
                if isinstance(b.get("t"), dict) and "value" in b["t"]:
                    types.add(b["t"]["value"])
            batch.clear()

    for node in sorted(nodes):
        term = f"<{urllib.parse.quote(node, safe=_IRI_SAFE)}>"
        if sum(len(t) + 1 for t in batch) + len(term) > max_query_chars:
            ask()
        batch.append(term)
    ask()
    return found
