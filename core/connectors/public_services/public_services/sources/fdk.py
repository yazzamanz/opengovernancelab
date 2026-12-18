"""Norway: Digdir's Felles datakatalog (FDK), read over SPARQL (issue #6).

Pass-through source: the catalogue already holds CPSV-AP-NO triples, so the
connector copies them unchanged.
"""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from typing import Any, Callable

from .. import vocab as v
from ..model import CONNECTOR_VERSION, Row, SourceProfile, Term, sha256_of

ENDPOINT = "https://sparql.fellesdatakatalog.digdir.no"
PAGE_SIZE = 5000

_LOVDATA_RE = re.compile(
    r"^https?://lovdata\.no/dokument/(?P<base>[A-Z]+)/(?P<kind>[a-z]+)/"
    r"(?P<date>\d{4}-\d{2}-\d{2})(?:-(?P<num>\d+))?(?P<rest>.*)$"
)


def parse_lovdata_url(url: str) -> dict[str, Any]:
    """Split a Lovdata document URL into its parts without resolving it.

    ``granularity`` is ``section`` when a section number is present, ``law`` when
    the URL names only the law (including a bare trailing ``§``), and ``unparsed``
    otherwise. Mapping to a law graph node or an ELI is issue #4.
    """
    match = _LOVDATA_RE.match(urllib.parse.unquote(url))
    if not match:
        return {"lovdata_doc": None, "section_raw": None, "granularity": "unparsed"}
    doc = f"{match['base']}/{match['kind']}/{match['date']}"
    if match["num"]:
        doc += f"-{match['num']}"
    rest = match["rest"]
    section = rest.split("§", 1)[1].strip() if "§" in rest else ""
    return {
        "lovdata_doc": doc,
        "section_raw": section or None,
        "granularity": "section" if section else "law",
    }


PROFILE = SourceProfile(
    key="fdk",
    jurisdiction="NO",
    source_url=ENDPOINT,
    export_mode="passthrough",
    service_types=(v.CPSV_PUBLIC_SERVICE,),
    id_sources={"platform.altinn.no": "altinn", "data.brreg.no": "brreg"},
    authority_id_pattern=r"/organizations/(\d{9})$",
    authority_id_scheme="no-orgnr",
    require_authority_id=True,
    legal_url_parser=parse_lovdata_url,
    legal_url_parser_name="lovdata",
)

_PREFIXES = "PREFIX cpsv: <http://purl.org/vocab/cpsv#>\n"
_LINKS = " ".join(f"<{p}>" for p in v.LINK_PREDICATES)
_EVENT_LINKS = " ".join(f"<{p}>" for p in v.EVENT_TO_SERVICE_PREDICATES)

COUNT_QUERY = _PREFIXES + "SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE { ?s a cpsv:PublicService }"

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
QUERY_SHA256 = sha256_of(*(QUERIES[name] for name in sorted(QUERIES)))

Fetcher = Callable[[str], dict[str, Any]]


def http_fetcher(endpoint: str = ENDPOINT, timeout: int = 180) -> Fetcher:
    """Return a function that runs one SPARQL query and returns the JSON result."""

    def run(query: str) -> dict[str, Any]:
        url = endpoint + "?" + urllib.parse.urlencode({"query": query})
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/sparql-results+json",
                "User-Agent": f"opengovernancelab-public-services/{CONNECTOR_VERSION}",
            },
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)

    return run


def _term(binding: dict[str, Any]) -> Term:
    kind = binding["type"]
    if kind == "uri":
        return Term("uri", binding["value"])
    if kind == "bnode":
        return Term("bnode", binding["value"])
    return Term("literal", binding["value"], binding.get("xml:lang"), binding.get("datatype"))


def _subject(binding: dict[str, Any]) -> str:
    return binding["value"] if binding["type"] == "uri" else "_:" + binding["value"]


def fetch_count(fetch: Fetcher) -> int:
    """Number of distinct public services the endpoint reports right now."""
    return int(fetch(COUNT_QUERY)["results"]["bindings"][0]["n"]["value"])


def fetch_rows(fetch: Fetcher, page_size: int = PAGE_SIZE) -> list[Row]:
    """All distinct triples for services and the records they link to, page by page."""
    seen: set[Row] = set()
    for name in sorted(QUERIES):
        offset = 0
        while True:
            page = fetch(f"{QUERIES[name]}\nLIMIT {page_size} OFFSET {offset}")
            bindings = page["results"]["bindings"]
            for b in bindings:
                seen.add((_subject(b["s"]), b["p"]["value"], _term(b["o"])))
            if len(bindings) < page_size:
                break
            offset += page_size
    return sorted(seen, key=lambda r: (r[0], r[1], r[2].kind, r[2].value, r[2].lang or "", r[2].datatype or ""))
