"""Country-neutral core: CPSV-AP triples in, normalised service records out.

Every source (a national catalogue, an API, a file) is reduced to *rows*:
``(subject, predicate, object)`` where subject and predicate are strings and the
object is a ``Term``. From there the same code builds records, checks them and
writes them, whatever the country. Country knowledge lives in a ``SourceProfile``.

Guardrails:

* Source facts only. Nothing is inferred, suggested or filled in.
* A missing value stays missing and is reported by ``validate``.
* When a source gives several different values, all of them are kept.
"""

from __future__ import annotations

import hashlib
import json
import sys
import urllib.parse
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, NamedTuple

from . import vocab as v

CONNECTOR_VERSION = "0.2.0"


class Term(NamedTuple):
    """Object of a triple. ``kind`` is ``uri``, ``bnode`` or ``literal``."""

    kind: str
    value: str
    lang: str | None = None
    datatype: str | None = None


Row = tuple[str, str, Term]  # subject ("_:x" for a blank node), predicate, object


def uri(value: str) -> Term:
    return Term("uri", sys.intern(value))


def lit(value: str, lang: str | None = None, datatype: str | None = None) -> Term:
    return Term("literal", value, lang, datatype)


@dataclass(frozen=True)
class SourceProfile:
    """Everything the core needs to know about one source."""

    key: str  # short name, used in record IDs: "fdk", "ptv"
    jurisdiction: str  # ISO 3166-1 alpha-2
    source_url: str
    export_mode: str = "passthrough"  # "passthrough": source RDF as is; "mapped": RDF made by us
    service_types: tuple[str, ...] = (v.CPSV_PUBLIC_SERVICE,)
    id_sources: Mapping[str, str] = field(default_factory=dict)  # host name -> short key
    authority_id_pattern: str | None = None  # regex on the authority URI, group 1 is the ID
    authority_id_scheme: str | None = None  # e.g. "no-orgnr"
    require_authority_id: bool = False
    legal_url_parser: Callable[[str], dict[str, Any]] | None = None
    legal_url_parser_name: str | None = None


# ------------------------------------------------------------------------ helpers


def _is_url(value: str) -> bool:
    return value.startswith(("http://", "https://", "urn:"))


def service_id(service_uri: str, identifier: str | None, profile: SourceProfile) -> str:
    """Record ID ``service:{source}:{local}``.

    Provisional: the shared data contract (issue #3) is not in the repository yet.
    The service URI stays in every record as the authoritative key.
    """
    host = urllib.parse.urlsplit(service_uri).netloc
    source = profile.id_sources.get(host, profile.key)
    if identifier and not _is_url(identifier):
        local = identifier
    else:
        tail = service_uri.rstrip("/#")
        local = tail.rsplit("#", 1)[-1] if "#" in tail else tail.rsplit("/", 1)[-1]
    return f"service:{source}:{local}"


def _by_language(terms: Iterable[Term]) -> tuple[dict[str, str], dict[str, list[str]]]:
    """Group literals by language tag; ``und`` holds untagged values.

    Returns ``(primary, variants)``. When a source gives several different values
    in one language, the connector cannot know which is right: ``primary`` takes
    the alphabetically first (deterministic, arbitrary) and ``variants`` lists all.
    """
    grouped: dict[str, set[str]] = defaultdict(set)
    for term in terms:
        value = term.value.strip()
        if value:
            grouped[term.lang or "und"].add(value)
    primary = {lang: sorted(values)[0] for lang, values in sorted(grouped.items())}
    variants = {lang: sorted(values) for lang, values in sorted(grouped.items()) if len(values) > 1}
    return primary, variants


class _Index:
    """Rows grouped by subject, then predicate."""

    def __init__(self, rows: Iterable[Row]):
        self.props: dict[str, dict[str, list[Term]]] = defaultdict(lambda: defaultdict(list))
        self.events_of: dict[str, set[str]] = defaultdict(set)  # service -> events pointing at it
        for s, p, o in rows:
            self.props[s][p].append(o)
            if p in v.EVENT_TO_SERVICE_PREDICATES and o.kind == "uri":
                self.events_of[o.value].add(s)

    def events(self, subject: str) -> list[dict[str, Any]]:
        """Events grouping a service, whichever side states the link."""
        refs = set(self.refs(subject, v.CV_IS_GROUPED_BY, v.CV_IS_GROUPED_BY_NO))
        event_types = set(v.EVENT_KINDS) | {v.CV_EVENT}
        refs |= {e for e in self.events_of.get(subject, ()) if self.types(e) & event_types}
        out = []
        for ref in sorted(refs):
            kinds = sorted(v.EVENT_KINDS[t] for t in self.types(ref) if t in v.EVENT_KINDS)
            out.append({"uri": ref, "kind": kinds[0] if kinds else "event", "label": self.label(ref)})
        return out

    def objects(self, subject: str, predicate: str) -> list[Term]:
        node = self.props.get(subject)
        return node.get(predicate, []) if node else []

    def refs(self, subject: str, *predicates: str) -> list[str]:
        """Distinct IRI or blank-node objects, sorted."""
        found = set()
        for predicate in predicates:
            for o in self.objects(subject, predicate):
                if o.kind != "literal":
                    found.add(o.value if o.kind == "uri" else "_:" + o.value.removeprefix("_:"))
        return sorted(found)

    def types(self, subject: str) -> set[str]:
        return {o.value for o in self.objects(subject, v.RDF_TYPE)}

    def label(self, subject: str) -> dict[str, str]:
        for predicate in v.LABEL_PREDICATES:
            primary, _ = _by_language(self.objects(subject, predicate))
            if primary:
                return primary
        return {}

    def literals(self, subject: str, predicate: str) -> list[str]:
        return sorted({o.value.strip() for o in self.objects(subject, predicate) if o.value.strip()})


def _concepts(index: _Index, refs: list[str]) -> list[dict[str, Any]]:
    return [{"uri": ref, "label": index.label(ref)} for ref in refs]


# ------------------------------------------------------------------ build records


def build_records(
    rows: Iterable[Row], profile: SourceProfile, retrieved_at: str, query_sha256: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Turn rows into service records and source-asserted legal links."""
    import re

    index = _Index(rows)
    authority_re = re.compile(profile.authority_id_pattern) if profile.authority_id_pattern else None
    service_types = set(profile.service_types)

    services: list[dict[str, Any]] = []
    links: list[dict[str, Any]] = []
    for subject in sorted(index.props):
        types = index.types(subject)
        if not types & service_types:
            continue
        props = index.props[subject]
        identifiers = sorted({o.value for o in props.get(v.DCT_IDENTIFIER, [])})
        identifier = identifiers[0] if identifiers else None
        sid = service_id(subject, identifier, profile)
        title, title_variants = _by_language(props.get(v.DCT_TITLE, []))
        description, description_variants = _by_language(props.get(v.DCT_DESCRIPTION, []))
        keyword_terms = props.get(v.DCT_KEYWORD, []) + props.get(v.DCAT_KEYWORD, [])
        keywords = sorted({(o.lang or "und", o.value.strip()) for o in keyword_terms if o.value.strip()})

        authorities = []
        for role, predicate in (("competent_authority", v.CV_COMPETENT_AUTHORITY), ("owner", v.CV_OWNED_BY)):
            for ref in index.refs(subject, predicate):
                match = authority_re.search(ref) if authority_re else None
                authorities.append(
                    {
                        "uri": ref,
                        "role": role,
                        "id": match.group(1) if match else None,
                        "id_scheme": profile.authority_id_scheme if match else None,
                        "name": index.label(ref),
                    }
                )
        contacts = [
            {
                "uri": ref,
                "email": index.literals(ref, v.CV_EMAIL),
                "telephone": index.literals(ref, v.CV_TELEPHONE),
                "page": sorted({o.value for o in index.objects(ref, v.CV_CONTACT_PAGE)}),
            }
            for ref in index.refs(subject, v.CV_CONTACT_POINT)
        ]
        provenance = {
            "source": profile.key,
            "source_url": profile.source_url,
            "source_uri": subject,
            "retrieved_at": retrieved_at,
            "query_sha256": query_sha256,
        }
        service_links = _legal_links(index, subject, sid, profile, provenance)
        links.extend(service_links)
        services.append(
            {
                "id": sid,
                "type": "public_service",
                "jurisdiction": profile.jurisdiction,
                "uri": subject,
                "identifier": identifier,
                "rdf_types": sorted(types),
                "title": title,
                "title_variants": title_variants,
                "description": description,
                "description_variants": description_variants,
                "keywords": [{"lang": lang, "value": value} for lang, value in keywords],
                "competent_authority": authorities,
                "contact_points": contacts,
                "audiences": _concepts(index, index.refs(subject, v.DCT_AUDIENCE)),
                "events": index.events(subject),
                "thematic_areas": _concepts(index, index.refs(subject, v.CV_THEMATIC_AREA)),
                "classifications": _concepts(index, index.refs(subject, v.CV_IS_CLASSIFIED_BY)),
                "spatial": _concepts(index, index.refs(subject, v.DCT_SPATIAL)),
                "legal_link_count": len(service_links),
                "other_predicates": sorted(set(props) - v.MODELLED_PREDICATES),
                "provenance": provenance,
            }
        )
    return services, links


def _legal_links(
    index: _Index, subject: str, sid: str, profile: SourceProfile, provenance: dict[str, Any]
) -> list[dict[str, Any]]:
    """Legal links exactly as the source states them, with the pattern used.

    CPSV-AP asks for ``service -> rule -> legal resource`` (``rule_chain``) or
    ``service -> legal resource`` (``legal_resource``). ``direct_url`` is a
    shortcut some sources take: ``cpsv:follows`` pointing straight at a web page.
    """
    found: set[tuple[str, str | None, str | None, str | None]] = set()

    def targets(legal_resource: str) -> list[str]:
        see_also = index.refs(legal_resource, v.RDFS_SEE_ALSO)
        return see_also or [legal_resource]

    for rule in index.refs(subject, v.CPSV_FOLLOWS):
        if v.CPSV_RULE in index.types(rule):
            resources = index.refs(rule, v.CPSV_IMPLEMENTS)
            if not resources:
                found.add(("rule_without_legal_resource", rule, None, None))
            for resource in resources:
                for target in targets(resource):
                    found.add(("rule_chain", rule, resource, target))
        else:
            found.add(("direct_url", None, None, rule))
    for resource in index.refs(subject, v.CV_HAS_LEGAL_RESOURCE):
        for target in targets(resource):
            found.add(("legal_resource", None, resource, target))

    links = []
    ordered = sorted(found, key=lambda item: tuple(part or "" for part in item))
    for ordinal, (pattern, rule, resource, target) in enumerate(ordered, start=1):
        parsed = profile.legal_url_parser(target) if (profile.legal_url_parser and target) else {}
        links.append(
            {
                "id": f"link:{sid}:legal:{ordinal}",
                "type": "service_legal_link",
                "service_id": sid,
                "service_uri": subject,
                "pattern": pattern,
                "rule_uri": rule,
                "legal_resource_uri": resource,
                "legal_resource_title": index.label(resource) if resource else {},
                "target_url": target,
                "parser": profile.legal_url_parser_name if parsed else None,
                "parsed": parsed,
                "asserted_by": "source",
                "provenance": provenance,
            }
        )
    return links


# ------------------------------------------------------------------------ validate

PROVENANCE_FIELDS = ("source", "source_url", "source_uri", "retrieved_at", "query_sha256")


def validate(
    services: list[dict[str, Any]],
    links: list[dict[str, Any]],
    expected_count: int | None,
    profile: SourceProfile,
) -> dict[str, Any]:
    """Check the hard criteria and return a report. Nothing is repaired here."""
    missing_title = [s["id"] for s in services if not s["title"]]
    missing_authority = [s["id"] for s in services if not s["competent_authority"]]
    missing_authority_id = (
        [s["id"] for s in services if any(a["id"] is None for a in s["competent_authority"])]
        if profile.require_authority_id
        else []
    )
    id_counts = Counter(s["id"] for s in services)
    duplicate_ids = sorted(i for i, n in id_counts.items() if n > 1)
    missing_provenance = [
        r["id"] for r in services + links if any(not r["provenance"].get(k) for k in PROVENANCE_FIELDS)
    ]
    count_matches = expected_count is None or expected_count == len(services)
    ok = count_matches and not (
        missing_title or missing_authority or missing_authority_id or duplicate_ids or missing_provenance
    )
    hosts = Counter(urllib.parse.urlsplit(s["uri"]).netloc for s in services)
    authority_ids = {a["id"] or a["uri"] for s in services for a in s["competent_authority"]}

    def having(key: str) -> int:
        return sum(1 for s in services if s[key])

    return {
        "ok": ok,
        "source": profile.key,
        "jurisdiction": profile.jurisdiction,
        "export_mode": profile.export_mode,
        "service_count": len(services),
        "endpoint_count": expected_count,
        "count_matches_endpoint": count_matches,
        "services_by_host": dict(sorted(hosts.items())),
        "distinct_competent_authorities": len(authority_ids),
        "services_with_conflicting_text": sum(
            1 for s in services if s["title_variants"] or s["description_variants"]
        ),
        "services_with_keywords": having("keywords"),
        "services_with_contact_point": having("contact_points"),
        "services_with_audience": having("audiences"),
        "services_with_event": having("events"),
        "services_with_thematic_area": having("thematic_areas"),
        "services_with_classification": having("classifications"),
        "services_with_spatial": having("spatial"),
        "services_with_legal_links": having("legal_link_count"),
        "legal_link_count": len(links),
        "distinct_legal_targets": len({link["target_url"] for link in links if link["target_url"]}),
        "legal_links_by_pattern": dict(sorted(Counter(link["pattern"] for link in links).items())),
        "unmodelled_predicates": sorted({p for s in services for p in s["other_predicates"]}),
        "missing_title": missing_title,
        "missing_competent_authority": missing_authority,
        "missing_authority_id": missing_authority_id,
        "duplicate_ids": duplicate_ids,
        "missing_provenance": missing_provenance,
    }


# --------------------------------------------------------------------------- write

_NT_SIMPLE = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\r": "\\r", "\t": "\\t"}
_NT_LINE_BREAKS = {0x85, 0x2028, 0x2029}
_IRI_SAFE = ":/?#[]@!$&'()*+,;=%~-._"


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
    return "<" + urllib.parse.quote(value, safe=_IRI_SAFE) + ">"


def _nt_node(value: str) -> str:
    if value.startswith("_:"):
        return "_:b" + "".join(ch for ch in value[2:] if ch.isalnum())
    return _nt_iri(value)


def _nt_term(term: Term) -> str:
    if term.kind == "uri":
        return _nt_iri(term.value)
    if term.kind == "bnode":
        return _nt_node("_:" + term.value.removeprefix("_:"))
    literal = '"' + _nt_escape(term.value) + '"'
    if term.lang:
        return f"{literal}@{term.lang}"
    if term.datatype:
        return f"{literal}^^{_nt_iri(term.datatype)}"
    return literal


def to_ntriples(rows: Iterable[Row]) -> str:
    """Sorted, de-duplicated N-Triples (which is valid Turtle)."""
    lines = {f"{_nt_node(s)} {_nt_iri(p)} {_nt_term(o)} ." for s, p, o in rows}
    return "\n".join(sorted(lines)) + "\n"


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def run(
    rows: list[Row],
    profile: SourceProfile,
    out_dir: Path,
    prefix: str,
    retrieved_at: str,
    query_sha256: str,
    expected_count: int | None = None,
    extra: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Normalise, validate and write one source. Returns the validation report."""
    services, links = build_records(rows, profile, retrieved_at, query_sha256)
    report = validate(services, links, expected_count, profile)
    ntriples = to_ntriples(rows)
    report.update(
        {
            "retrieved_at": retrieved_at,
            "source_url": profile.source_url,
            "connector_version": CONNECTOR_VERSION,
            "query_sha256": query_sha256,
            "triple_count": ntriples.count("\n"),
        }
    )
    report.update(extra or {})
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_jsonl(out_dir / f"{prefix}_services.jsonl", services)
    _write_jsonl(out_dir / f"{prefix}_legal_links.jsonl", links)
    (out_dir / f"{prefix}_services.ttl").write_text(ntriples, encoding="utf-8")
    (out_dir / f"{prefix}_services.manifest.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return report


def sha256_of(*parts: str) -> str:
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()
