"""Finland: Suomi.fi Finnish Service Catalogue (PTV), read over its open JSON API.

Mapped source: PTV is not RDF, so this module turns each JSON service into
CPSV-AP triples. The mapping is a first draft made for the lab run and has not
been reviewed by anyone who maintains PTV:

==========================  ==========================================
PTV field                   CPSV-AP
==========================  ==========================================
serviceNames (Name)         dct:title
serviceDescriptions         dct:description (Description, else Summary)
keywords                    dcat:keyword
organizations (Responsible) cv:hasCompetentAuthority
targetGroups                dct:audience (skos:Concept)
lifeEvents                  cv:isGroupedBy (cv:LifeEvent)
serviceClasses              cv:thematicArea (skos:Concept)
ontologyTerms               cv:isClassifiedBy (skos:Concept)
areas / areaType            dct:spatial (dct:Location)
legislation                 cv:hasLegalResource (eli:LegalResource)
generalDescriptionId        dct:isVersionOf (left unmodelled on purpose)
==========================  ==========================================

Municipality, region and legal-resource nodes have no IRI in PTV. They get
``urn:ogl:fi:...`` names, which are placeholders and not official identifiers.
"""

from __future__ import annotations

import hashlib
import json
import urllib.error
import urllib.request
from typing import Any, Callable, Iterable

from .. import vocab as v
from ..model import CONNECTOR_VERSION, Row, SourceProfile, lit, sha256_of, uri

API = "https://api.palvelutietovaranto.suomi.fi/api/v11"
BATCH = 100  # the API returns at most 100 services per list call
COUNTRY_FI = "http://publications.europa.eu/resource/authority/country/FIN"
DCT_IS_VERSION_OF = v.DCT + "isVersionOf"

PROFILE = SourceProfile(
    key="ptv",
    jurisdiction="FI",
    source_url=API,
    export_mode="mapped",
    service_types=(v.CPSV_PUBLIC_SERVICE,),
    authority_id_pattern=r"/Organization/([0-9a-f-]{36})$",
    authority_id_scheme="fi-ptv-organization",
    require_authority_id=True,
)

MAPPING_VERSION = "ptv-v11-to-cpsv-ap/0.3"
QUERY_SHA256 = sha256_of(API, MAPPING_VERSION)

JsonFetcher = Callable[[str], Any]


def http_json(timeout: int = 120) -> JsonFetcher:
    def run(url: str) -> Any:
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/json",
                "User-Agent": f"opengovernancelab-public-services/{CONNECTOR_VERSION}",
            },
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)

    return run


def list_ids(fetch: JsonFetcher, limit: int | None = None) -> tuple[list[str], int]:
    """Service IDs in API order, and the number of pages the API reports."""
    ids: list[str] = []
    page, page_count = 1, 1
    while page <= page_count:
        data = fetch(f"{API}/Service?page={page}")
        page_count = data["pageCount"]
        ids.extend(item["id"] for item in data["itemList"])
        if limit is not None and len(ids) >= limit:
            return ids[:limit], page_count
        page += 1
    return ids, page_count


def _get_or_none(fetch: JsonFetcher, url: str) -> Any:
    """Result of one call, or None when the API answers 404."""
    try:
        return fetch(url)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise


def fetch_services(fetch: JsonFetcher, ids: list[str]) -> tuple[list[dict[str, Any]], list[str]]:
    """Details for the listed IDs, and the IDs the API lists but does not serve.

    PTV's listing can contain IDs whose detail call answers 404. Each ID missing
    from a batch is asked for once more on its own, so that every gap between the
    listing and the result is explained and not silently dropped.
    """
    services: list[dict[str, Any]] = []
    for start in range(0, len(ids), BATCH):
        batch = _get_or_none(fetch, f"{API}/Service/list?guids=" + ",".join(ids[start : start + BATCH]))
        services.extend(batch or [])
    returned = {s["id"] for s in services}
    unavailable: list[str] = []
    for missing in (i for i in ids if i not in returned):
        single = _get_or_none(fetch, f"{API}/Service/{missing}")
        if single is None:
            unavailable.append(missing)
        else:
            services.append(single)
    return services, unavailable


def _texts(items: Iterable[dict[str, Any]] | None) -> list[tuple[str, str | None]]:
    return [(i["value"], i.get("language")) for i in items or [] if i.get("value")]


def _concept(rows: list[Row], item: dict[str, Any], rdf_type: str, label_predicate: str) -> str | None:
    """Add a concept node and return its IRI (PTV's new IRI when it has one)."""
    node = item.get("newUri") or item.get("uri")
    if not node:
        return None
    rows.append((node, v.RDF_TYPE, uri(rdf_type)))
    for value, lang in _texts(item.get("name")):
        rows.append((node, label_predicate, lit(value, lang)))
    return node


def _location(rows: list[Row], kind: str, code: str, names: Iterable[dict[str, Any]] | None) -> str:
    node = f"urn:ogl:fi:{kind}:{code}"
    rows.append((node, v.RDF_TYPE, uri(v.DCT_LOCATION)))
    for value, lang in _texts(names):
        rows.append((node, v.SKOS_PREF_LABEL, lit(value, lang)))
    return node


def to_rows(service: dict[str, Any]) -> list[Row]:
    """CPSV-AP triples for one PTV service."""
    subject = f"{API}/Service/{service['id']}"
    rows: list[Row] = [
        (subject, v.RDF_TYPE, uri(v.CPSV_PUBLIC_SERVICE)),
        (subject, v.DCT_IDENTIFIER, lit(service["id"])),
    ]
    for name in service.get("serviceNames") or []:
        if name.get("type") == "Name" and name.get("value"):
            rows.append((subject, v.DCT_TITLE, lit(name["value"], name.get("language"))))
    descriptions = service.get("serviceDescriptions") or []
    chosen = [d for d in descriptions if d.get("type") == "Description" and d.get("value")] or [
        d for d in descriptions if d.get("type") == "Summary" and d.get("value")
    ]
    for d in chosen:
        rows.append((subject, v.DCT_DESCRIPTION, lit(d["value"], d.get("language"))))
    for value, lang in _texts(service.get("keywords")):
        rows.append((subject, v.DCAT_KEYWORD, lit(value, lang)))

    for entry in service.get("organizations") or []:
        organization = entry.get("organization")
        if entry.get("roleType") != "Responsible" or not organization:
            continue
        node = f"{API}/Organization/{organization['id']}"
        rows.append((subject, v.CV_COMPETENT_AUTHORITY, uri(node)))
        # PTV lists companies and associations too, so the node is not called a public organisation.
        rows.append((node, v.RDF_TYPE, uri(v.ORG_ORGANIZATION)))
        if organization.get("name"):
            rows.append((node, v.FOAF_NAME, lit(organization["name"])))

    for item in service.get("targetGroups") or []:
        node = _concept(rows, item, v.SKOS_CONCEPT, v.SKOS_PREF_LABEL)
        if node:
            rows.append((subject, v.DCT_AUDIENCE, uri(node)))
    for item in service.get("lifeEvents") or []:
        node = _concept(rows, item, v.CV_LIFE_EVENT, v.DCT_TITLE)
        if node:
            rows.append((node, v.RDF_TYPE, uri(v.CV_EVENT)))  # the EU rules look for the parent class
            if item.get("code"):
                rows.append((node, v.DCT_IDENTIFIER, lit(item["code"])))
            rows.append((subject, v.CV_IS_GROUPED_BY, uri(node)))
    for item in service.get("serviceClasses") or []:
        node = _concept(rows, item, v.SKOS_CONCEPT, v.SKOS_PREF_LABEL)
        if node:
            rows.append((subject, v.CV_THEMATIC_AREA, uri(node)))
    for item in service.get("ontologyTerms") or []:
        node = _concept(rows, item, v.SKOS_CONCEPT, v.SKOS_PREF_LABEL)
        if node:
            rows.append((subject, v.CV_IS_CLASSIFIED_BY, uri(node)))

    if service.get("areaType") in ("Nationwide", "NationwideExceptAlandIslands"):
        rows.append((subject, v.DCT_SPATIAL, uri(COUNTRY_FI)))
        rows.append((COUNTRY_FI, v.RDF_TYPE, uri(v.DCT_LOCATION)))
    for area in service.get("areas") or []:
        kind = (area.get("type") or "area").lower()
        if kind == "municipality":
            for m in area.get("municipalities") or []:
                rows.append((subject, v.DCT_SPATIAL, uri(_location(rows, kind, m["code"], m.get("name")))))
        elif area.get("code"):
            rows.append((subject, v.DCT_SPATIAL, uri(_location(rows, kind, area["code"], area.get("name")))))

    for law in service.get("legislation") or []:
        urls = sorted({w["url"] for w in law.get("webPages") or [] if w.get("url")})
        names = _texts(law.get("names"))
        if not urls and not names:
            continue
        digest = hashlib.sha256(json.dumps([urls, sorted(names, key=str)], ensure_ascii=False).encode()).hexdigest()
        node = f"urn:ogl:fi:legal:{digest[:16]}"
        rows.append((subject, v.CV_HAS_LEGAL_RESOURCE, uri(node)))
        rows.append((node, v.RDF_TYPE, uri(v.ELI_LEGAL_RESOURCE)))
        for value, lang in names:
            rows.append((node, v.DCT_TITLE, lit(value, lang)))
        for url in urls:
            rows.append((node, v.RDFS_SEE_ALSO, uri(url)))

    if service.get("generalDescriptionId"):
        rows.append((subject, DCT_IS_VERSION_OF, uri(f"{API}/GeneralDescription/{service['generalDescriptionId']}")))
    return rows


def rows_for(services: Iterable[dict[str, Any]]) -> list[Row]:
    seen: set[Row] = set()
    for service in services:
        seen.update(to_rows(service))
    return sorted(seen, key=lambda r: (r[0], r[1], r[2].kind, r[2].value, r[2].lang or "", r[2].datatype or ""))
