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

Consistency: the listing is pinned with ``dateBefore`` (services last modified
before the run started), so paging cannot drift while the download runs. A
service that is modified during the download is left out and reported, because
its detail would no longer be the version that was listed.

API version: this module reads v11. PTV has published v12 as a beta that needs
an API key (Suomi.fi developer news, 31 March 2026); moving to it is future work.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Callable, Iterable

from .. import vocab as v
from ..http import HttpConfig, NotFound, SourceError, get_json
from ..model import Row, SourceProfile, lit, sha256_of, uri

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
    # Publisher pages checked 18 December 2026. Both state CC0. Verified stays
    # false until DVV confirms the claim in writing.
    licence_claimed="CC0-1.0",
    licence_verified=False,
    licence_evidence=(
        "https://avoindata.fi/data/en/dataset/palvelutietovaranto (CC0 waiver). "
        "PTV terms of use dated 3.9.2026, section 7 "
        "(https://cdn.verkkopalvelu.suomi.fi/files/Kayttoehdot_Suomi.fi_palvelutietovaranto_2026_julkaistava_versio-5e0ae55ade279e9918960fc3b2d137f3.pdf): "
        "annetaan jatkohyödynnettäviksi CC0-lisenssillä. "
        "written confirmation requested from Digdir / DVV"
    ),
    attribution="Digital and Population Data Services Agency (DVV), Suomi.fi Finnish Service Catalogue",
)

MAPPING_VERSION = "ptv-v11-to-cpsv-ap/0.4"
QUERY_SHA256 = sha256_of(API, MAPPING_VERSION)

JsonFetcher = Callable[[str], Any]


def http_json(config: HttpConfig = HttpConfig()) -> JsonFetcher:
    """Return a function that fetches one API address, with retries."""

    def run(url: str) -> Any:
        return get_json(url, config=config)

    return run


def pin_from(retrieved_at: str) -> str:
    """``dateBefore`` value for a run: UTC, in the only format the API accepts."""
    return retrieved_at.rstrip("Z")[:19]


def list_ids(fetch: JsonFetcher, limit: int | None = None, pin: str | None = None) -> tuple[list[str], int]:
    """Service IDs in API order, and the number of pages the API reports."""
    suffix = f"&dateBefore={pin}" if pin else ""
    ids: list[str] = []
    page, page_count = 1, 1
    while page <= page_count:
        data = fetch(f"{API}/Service?page={page}{suffix}")
        if not isinstance(data, dict) or not isinstance(data.get("itemList"), list) or "pageCount" not in data:
            raise SourceError(f"PTV listing page {page} has no itemList/pageCount")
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
    except NotFound:
        return None


def fetch_services(
    fetch: JsonFetcher, ids: list[str], pin: str | None = None
) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """Details for the listed IDs.

    Returns ``(services, not_served, modified_after_pin)``:

    * ``not_served``: IDs the API lists but answers 404 for. Each ID missing from
      a batch is asked for once more on its own, so every gap is explained.
    * ``modified_after_pin``: services changed after the listing was pinned.
      They are left out, because their detail is no longer the listed version.
    """
    services: list[dict[str, Any]] = []
    for start in range(0, len(ids), BATCH):
        batch = _get_or_none(fetch, f"{API}/Service/list?guids=" + ",".join(ids[start : start + BATCH]))
        if batch is not None and not isinstance(batch, list):
            raise SourceError("PTV batch answer is not a list")
        services.extend(batch or [])
    returned = {s["id"] for s in services}
    not_served: list[str] = []
    for missing in (i for i in ids if i not in returned):
        single = _get_or_none(fetch, f"{API}/Service/{missing}")
        if single is None:
            not_served.append(missing)
        else:
            services.append(single)
    modified_after_pin: list[str] = []
    if pin:
        kept = []
        for service in services:
            if (service.get("modified") or "")[:19] > pin:
                modified_after_pin.append(service["id"])
            else:
                kept.append(service)
        services = kept
    return services, not_served, modified_after_pin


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
