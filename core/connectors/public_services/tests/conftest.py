"""Shared fixtures for the public_services connector tests. No network is used."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from public_services import vocab as v
from public_services.model import lit, uri

FIXTURES = Path(__file__).parent / "fixtures"
RETRIEVED_AT = "2026-12-18T12:00:00Z"
SHA = "a" * 64
ORG = "https://organization-catalogue.fellesdatakatalog.digdir.no/organizations/"
BRREG = "https://data.brreg.no/oppgaveregisteret/api/skjema/103"
ALTINN = "https://platform.altinn.no/resourceRegistry/ssb-vedtak"


def fdk_rows():
    """Small hand-made rows shaped like FDK data, for unit tests of the core."""
    return [
        (BRREG, v.RDF_TYPE, uri(v.CPSV_PUBLIC_SERVICE)),
        (BRREG, v.DCT_IDENTIFIER, lit("103")),
        (BRREG, v.DCT_TITLE, lit("Konsernmelding", "nb")),
        (BRREG, v.DCT_DESCRIPTION, lit("Holde oversikt over grunndata. ", "nb")),
        (BRREG, v.CV_COMPETENT_AUTHORITY, uri(ORG + "974760673")),
        (BRREG, v.CPSV_FOLLOWS, uri("https://lovdata.no/dokument/NL/lov/1970-01-16-1/§")),
        (BRREG, v.CPSV_FOLLOWS, uri("https://lovdata.no/dokument/NL/lov/1997-06-13-44/§8-2a")),
        (ORG + "974760673", v.RDF_TYPE, uri(v.ROV + "RegisteredOrganization")),
        (ORG + "974760673", v.ROV_LEGAL_NAME, lit("REGISTERENHETEN I BRØNNØYSUND")),
        (ALTINN, v.RDF_TYPE, uri(v.CPSV_PUBLIC_SERVICE)),
        (ALTINN, v.DCT_IDENTIFIER, lit("ssb-vedtak")),
        (ALTINN, v.DCT_TITLE, lit("Lese vedtaksbrev fra SSB", "nb")),
        (ALTINN, v.DCT_TITLE, lit("Lese vedtaksbrev frå SSB", "nn")),
        (ALTINN, v.DCT_TITLE, lit("Read decision letters", "en")),
        (ALTINN, v.DCT_TITLE, lit("Lese vedtaksbrev", "en")),
        (ALTINN, v.DCT_DESCRIPTION, lit('Info om "tvangsmulkt"\nog plikt', "nb")),
        (ALTINN, v.DCT_KEYWORD, lit("statistikk", "nb")),
        (ALTINN, v.CV_COMPETENT_AUTHORITY, uri(ORG + "971526920")),
        (ALTINN, v.CV_CONTACT_POINT, uri(ALTINN + "/contactpoint/0")),
        (ALTINN + "/contactpoint/0", v.RDF_TYPE, uri(v.CV_CONTACT_POINT_CLASS)),
        (ALTINN + "/contactpoint/0", v.CV_EMAIL, lit("post@ssb.no")),
    ]


class RecordedSparql:
    """Answers the connector's SPARQL queries from a recorded real slice of FDK."""

    def __init__(self, count=None, count_after=None, mutate=None, linked_count=None, record_ids=None):
        slice_ = json.loads((FIXTURES / "fdk_slice.sparql.json").read_text("utf-8"))
        self.bindings = slice_["bindings"]
        described = len({b["s"]["value"] for b in self.bindings["linked"]})  # what the endpoint holds
        if mutate:
            mutate(self.bindings)
        self.services = slice_["services"]
        self.counts = [count if count is not None else len(self.services)]
        self.counts.append(count_after if count_after is not None else self.counts[0])
        self.linked_count = linked_count if linked_count is not None else described
        self.queries = []
        uris = sorted(self.services)
        self.record_ids = record_ids if record_ids is not None else {
            uri: [f"{n:08x}-0000-4000-8000-000000000000"] for n, uri in enumerate(uris)}

    def _name(self, query):
        if "cpsv:implements" in query:
            return "legal"
        if "?s ?link ?svc" in query:
            return "events"
        if "?link ?s" in query:
            return "linked"
        return "services"

    def __call__(self, query):
        self.queries.append(query)
        if "foaf:primaryTopic" in query:
            rows = [{"s": {"type": "uri", "value": uri}, "id": {"type": "literal", "value": value}}
                    for uri, values in sorted(self.record_ids.items()) for value in values]
            return {"results": {"bindings": rows}}
        if "COUNT(DISTINCT ?s)" in query and "?link ?s" in query:
            return {"results": {"bindings": [{"n": {"type": "literal", "value": str(self.linked_count)}}]}}
        if "COUNT(DISTINCT ?s)" in query:
            value = self.counts.pop(0) if len(self.counts) > 1 else self.counts[0]
            return {"results": {"bindings": [{"n": {"type": "literal", "value": str(value)}}]}}
        rows = self.bindings[self._name(query)]
        limit = int(query.split("LIMIT ")[1].split()[0])
        offset = int(query.split("OFFSET ")[1].split()[0])
        return {"results": {"bindings": rows[offset : offset + limit]}}


@pytest.fixture
def recorded():
    return RecordedSparql


def require_conformance():
    """rdflib and pyshacl, or a skip. CI sets OGL_REQUIRE_CONFORMANCE=1 so that it cannot skip."""
    try:
        import pyshacl  # noqa: F401
        import rdflib  # noqa: F401
    except ImportError:
        if os.environ.get("OGL_REQUIRE_CONFORMANCE") == "1":
            raise
        pytest.skip("rdflib/pyshacl not installed (pip install '.[conformance]')")
