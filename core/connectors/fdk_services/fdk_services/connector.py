"""FDK public service connector (issue #6, E2-01).

Reads every ``cpsv:PublicService`` from Digdir's Felles datakatalog (FDK) SPARQL
endpoint and writes three deterministic artefacts:

* ``fdk_services.jsonl``     one normalised record per service
* ``fdk_legal_links.jsonl``  one record per ``cpsv:follows`` link asserted by the source
* ``fdk_services.ttl``       the source triples, sorted (N-Triples, which is valid Turtle)

Guardrails:

* Source facts only. Nothing is inferred, suggested or filled in. A missing value
  stays missing and is reported by ``validate``.
* Legal links are copied as the source states them. Resolving a Lovdata URL to a
  law graph node is the job of the ID resolver (issue #4), not of this connector.
* Standard library only, so the connector adds no dependency to the repository.
"""

from __future__ import annotations

import hashlib
import json
import re
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

ENDPOINT = "https://sparql.fellesdatakatalog.digdir.no"
SOURCE_NAME = "fdk"
CONNECTOR_VERSION = "0.1.0"
PAGE_SIZE = 5000

RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
CPSV_PUBLIC_SERVICE = "http://purl.org/vocab/cpsv#PublicService"
CPSV_FOLLOWS = "http://purl.org/vocab/cpsv#follows"
DCT_TITLE = "http://purl.org/dc/terms/title"
DCT_DESCRIPTION = "http://purl.org/dc/terms/description"
DCT_IDENTIFIER = "http://purl.org/dc/terms/identifier"
DCT_KEYWORD = "http://purl.org/dc/terms/keyword"
DCAT_KEYWORD = "http://www.w3.org/ns/dcat#keyword"
CV_COMPETENT_AUTHORITY = "http://data.europa.eu/m8g/hasCompetentAuthority"
CV_CONTACT_POINT = "http://data.europa.eu/m8g/contactPoint"

KNOWN_PREDICATES = {
    RDF_TYPE,
    CPSV_FOLLOWS,
    DCT_TITLE,
    DCT_DESCRIPTION,
    DCT_IDENTIFIER,
    DCT_KEYWORD,
    DCAT_KEYWORD,
    CV_COMPETENT_AUTHORITY,
    CV_CONTACT_POINT,
}

COUNT_QUERY = (
    "PREFIX cpsv: <http://purl.org/vocab/cpsv#>\n"
    "SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE { ?s a cpsv:PublicService }"
)

# DISTINCT because the endpoint's default graph is a union and repeats triples.
TRIPLES_QUERY = (
    "PREFIX cpsv: <http://purl.org/vocab/cpsv#>\n"
    "SELECT DISTINCT ?s ?p ?o WHERE { ?s a cpsv:PublicService ; ?p ?o }\n"
    "ORDER BY ?s ?p ?o"
)

# Short source keys used in record IDs. An unknown host falls back to the host name.
SOURCE_KEYS = {"platform.altinn.no": "altinn", "data.brreg.no": "brreg"}

_ORGNR_RE = re.compile(r"/organizations/(\d{9})$")
_LOVDATA_RE = re.compile(
    r"^https?://lovdata\.no/dokument/(?P<base>[A-Z]+)/(?P<kind>[a-z]+)/"
    r"(?P<date>\d{4}-\d{2}-\d{2})(?:-(?P<num>\d+))?(?P<rest>.*)$"
)

Fetcher = Callable[[str], dict[str, Any]]


# --------------------------------------------------------------------------- fetch


def http_fetcher(endpoint: str = ENDPOINT, timeout: int = 120) -> Fetcher:
    """Return a function that runs one SPARQL query and returns the JSON result."""

    def run(query: str) -> dict[str, Any]:
        url = endpoint + "?" + urllib.parse.urlencode({"query": query})
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/sparql-results+json",
                "User-Agent": f"opengovernancelab-fdk-services/{CONNECTOR_VERSION}",
            },
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)

    return run


def fetch_count(fetch: Fetcher) -> int:
    """Number of distinct public services the endpoint reports right now."""
    bindings = fetch(COUNT_QUERY)["results"]["bindings"]
    return int(bindings[0]["n"]["value"])


def fetch_triples(fetch: Fetcher, page_size: int = PAGE_SIZE) -> list[dict[str, Any]]:
    """All distinct triples whose subject is a public service, read page by page."""
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        page = fetch(f"{TRIPLES_QUERY}\nLIMIT {page_size} OFFSET {offset}")
        bindings = page["results"]["bindings"]
        rows.extend(bindings)
        if len(bindings) < page_size:
            return rows
        offset += page_size


# ----------------------------------------------------------------------- normalise


def service_id(uri: str, identifier: str | None) -> str:
    """Record ID ``service:{source}:{identifier}``.

    Provisional: the shared data contract (issue #3) is not in the repository yet.
    The service URI stays in every record as the authoritative key, so IDs can be
    re-issued without loss when the contract fixes the final form.
    """
    host = urllib.parse.urlsplit(uri).netloc
    source = SOURCE_KEYS.get(host, host)
    local = identifier if identifier else uri.rstrip("/").rsplit("/", 1)[-1]
    return f"service:{source}:{local}"


def orgnr_from_authority(uri: str) -> str | None:
    """Nine-digit organisation number from an FDK organisation-catalogue URI."""
    match = _ORGNR_RE.search(uri)
    return match.group(1) if match else None


def parse_lovdata_url(url: str) -> dict[str, Any]:
    """Split a Lovdata document URL into its parts without resolving it.

    ``granularity`` is ``section`` when a section number is present, ``law`` when
    the URL names only the law (including a bare trailing ``§``), and
    ``unparsed`` when the URL is not a Lovdata document URL.
    """
    decoded = urllib.parse.unquote(url)
    match = _LOVDATA_RE.match(decoded)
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


def _by_language(terms: Iterable[dict[str, Any]]) -> tuple[dict[str, str], dict[str, list[str]]]:
    """Group literals by language tag; ``und`` holds untagged values.

    Returns ``(primary, variants)``. The source sometimes gives several different
    values in one language for the same service. The connector cannot know which
    one is right, so ``primary`` takes the alphabetically first (a deterministic,
    arbitrary choice) and ``variants`` lists every value for each such language.
    """
    grouped: dict[str, set[str]] = defaultdict(set)
    for term in terms:
        value = term["value"].strip()
        if value:
            grouped[term.get("xml:lang") or "und"].add(value)
    primary = {lang: sorted(values)[0] for lang, values in sorted(grouped.items())}
    variants = {lang: sorted(values) for lang, values in sorted(grouped.items()) if len(values) > 1}
    return primary, variants


def build_records(
    rows: list[dict[str, Any]], retrieved_at: str, endpoint: str = ENDPOINT
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Turn SPARQL rows into service records and source-asserted legal links."""
    query_sha = hashlib.sha256(TRIPLES_QUERY.encode()).hexdigest()
    by_subject: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for row in rows:
        by_subject[row["s"]["value"]][row["p"]["value"]].append(row["o"])

    services: list[dict[str, Any]] = []
    links: list[dict[str, Any]] = []
    for uri in sorted(by_subject):
        props = by_subject[uri]
        identifiers = sorted({o["value"] for o in props.get(DCT_IDENTIFIER, [])})
        identifier = identifiers[0] if identifiers else None
        sid = service_id(uri, identifier)
        authorities = sorted({o["value"] for o in props.get(CV_COMPETENT_AUTHORITY, [])})
        keyword_terms = props.get(DCT_KEYWORD, []) + props.get(DCAT_KEYWORD, [])
        keywords = sorted(
            {(o.get("xml:lang") or "und", o["value"].strip()) for o in keyword_terms if o["value"].strip()}
        )
        follows = sorted({o["value"] for o in props.get(CPSV_FOLLOWS, [])})
        title, title_variants = _by_language(props.get(DCT_TITLE, []))
        description, description_variants = _by_language(props.get(DCT_DESCRIPTION, []))
        provenance = {
            "source": SOURCE_NAME,
            "source_url": endpoint,
            "source_uri": uri,
            "retrieved_at": retrieved_at,
            "query_sha256": query_sha,
        }
        services.append(
            {
                "id": sid,
                "type": "public_service",
                "uri": uri,
                "identifier": identifier,
                "title": title,
                "title_variants": title_variants,
                "description": description,
                "description_variants": description_variants,
                "keywords": [{"lang": lang, "value": value} for lang, value in keywords],
                "competent_authority": [
                    {"uri": a, "orgnr": orgnr_from_authority(a)} for a in authorities
                ],
                "contact_points": sorted({o["value"] for o in props.get(CV_CONTACT_POINT, [])}),
                "legal_link_count": len(follows),
                "other_predicates": sorted(set(props) - KNOWN_PREDICATES),
                "provenance": provenance,
            }
        )
        for ordinal, target in enumerate(follows, start=1):
            links.append(
                {
                    "id": f"link:{sid}:follows:{ordinal}",
                    "type": "service_legal_link",
                    "service_id": sid,
                    "service_uri": uri,
                    "predicate": CPSV_FOLLOWS,
                    "target_url": target,
                    **parse_lovdata_url(target),
                    "asserted_by": "source",
                    "provenance": provenance,
                }
            )
    return services, links


# ------------------------------------------------------------------------ validate


def validate(
    services: list[dict[str, Any]], links: list[dict[str, Any]], expected_count: int | None
) -> dict[str, Any]:
    """Check the acceptance criteria of issue #6 and return a report.

    ``ok`` is false when a hard criterion fails. Nothing is repaired here.
    """
    missing_title = [s["id"] for s in services if not s["title"]]
    missing_authority = [s["id"] for s in services if not s["competent_authority"]]
    missing_orgnr = [
        s["id"] for s in services if any(a["orgnr"] is None for a in s["competent_authority"])
    ]
    ids = [s["id"] for s in services]
    duplicate_ids = sorted({i for i in ids if ids.count(i) > 1}) if len(set(ids)) != len(ids) else []
    required = ("source", "source_url", "source_uri", "retrieved_at", "query_sha256")
    missing_provenance = [
        r["id"] for r in services + links if any(not r["provenance"].get(k) for k in required)
    ]
    orgnrs = {a["orgnr"] for s in services for a in s["competent_authority"] if a["orgnr"]}
    hosts: dict[str, int] = defaultdict(int)
    for s in services:
        hosts[urllib.parse.urlsplit(s["uri"]).netloc] += 1
    granularity: dict[str, int] = defaultdict(int)
    for link in links:
        granularity[link["granularity"]] += 1
    count_matches = expected_count is None or expected_count == len(services)
    ok = not (
        missing_title or missing_authority or missing_orgnr or duplicate_ids or missing_provenance
    ) and count_matches
    return {
        "ok": ok,
        "service_count": len(services),
        "endpoint_count": expected_count,
        "count_matches_endpoint": count_matches,
        "services_by_host": dict(sorted(hosts.items())),
        "distinct_competent_authorities": len(orgnrs),
        "services_with_conflicting_text": sum(
            1 for s in services if s["title_variants"] or s["description_variants"]
        ),
        "services_with_keywords": sum(1 for s in services if s["keywords"]),
        "services_with_contact_point": sum(1 for s in services if s["contact_points"]),
        "services_with_legal_links": sum(1 for s in services if s["legal_link_count"]),
        "legal_link_count": len(links),
        "distinct_legal_targets": len({link["target_url"] for link in links}),
        "legal_links_by_granularity": dict(sorted(granularity.items())),
        "unmodelled_predicates": sorted({p for s in services for p in s["other_predicates"]}),
        "missing_title": missing_title,
        "missing_competent_authority": missing_authority,
        "missing_orgnr": missing_orgnr,
        "duplicate_ids": duplicate_ids,
        "missing_provenance": missing_provenance,
    }


# --------------------------------------------------------------------------- write


_NT_SIMPLE = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\r": "\\r", "\t": "\\t"}
_NT_LINE_BREAKS = {0x85, 0x2028, 0x2029}


def _nt_escape(value: str) -> str:
    """Escape a literal so that it always stays on one physical line."""
    out = []
    for char in value:
        code = ord(char)
        if char in _NT_SIMPLE:
            out.append(_NT_SIMPLE[char])
        elif code < 0x20 or code == 0x7F or code in _NT_LINE_BREAKS:
            out.append(f"\\u{code:04X}")
        else:
            out.append(char)
    return "".join(out)


def _nt_iri(value: str) -> str:
    """IRI in N-Triples form; characters not allowed in an IRI are percent-encoded."""
    return "<" + urllib.parse.quote(value, safe=":/?#[]@!$&'()*+,;=%~-._") + ">"


def _nt_term(term: dict[str, Any]) -> str:
    kind = term["type"]
    if kind == "uri":
        return _nt_iri(term["value"])
    if kind == "bnode":
        return "_:" + re.sub(r"[^A-Za-z0-9]", "", term["value"])
    literal = '"' + _nt_escape(term["value"]) + '"'
    if term.get("xml:lang"):
        return f"{literal}@{term['xml:lang']}"
    if term.get("datatype"):
        return f"{literal}^^{_nt_iri(term['datatype'])}"
    return literal


def to_ntriples(rows: list[dict[str, Any]]) -> str:
    """Sorted, de-duplicated N-Triples for the source rows."""
    lines = {f"{_nt_term(r['s'])} {_nt_term(r['p'])} {_nt_term(r['o'])} ." for r in rows}
    return "\n".join(sorted(lines)) + "\n"


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def run(
    out_dir: Path,
    fetch: Fetcher | None = None,
    retrieved_at: str | None = None,
    endpoint: str = ENDPOINT,
) -> dict[str, Any]:
    """Fetch, normalise, validate and write. Returns the validation report."""
    fetch = fetch or http_fetcher(endpoint)
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    count_before = fetch_count(fetch)
    rows = fetch_triples(fetch)
    count_after = fetch_count(fetch)
    services, links = build_records(rows, retrieved_at, endpoint)
    report = validate(services, links, count_after)
    report["endpoint_count_before_fetch"] = count_before
    report["source_changed_during_fetch"] = count_before != count_after
    report["retrieved_at"] = retrieved_at
    report["source_url"] = endpoint
    report["connector_version"] = CONNECTOR_VERSION
    report["query_sha256"] = hashlib.sha256(TRIPLES_QUERY.encode()).hexdigest()
    report["triple_count"] = len({(r["s"]["value"], r["p"]["value"], json.dumps(r["o"], sort_keys=True)) for r in rows})

    out_dir.mkdir(parents=True, exist_ok=True)
    _write_jsonl(out_dir / "fdk_services.jsonl", services)
    _write_jsonl(out_dir / "fdk_legal_links.jsonl", links)
    (out_dir / "fdk_services.ttl").write_text(to_ntriples(rows), encoding="utf-8")
    (out_dir / "fdk_services.manifest.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return report
