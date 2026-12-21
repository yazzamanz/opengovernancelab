"""Build and normalise every id in the shared data contract (issue #4)."""

from .builders import (
    InvalidId,
    budget_id,
    budget_id_from_post_id,
    kostra_id,
    region_id,
    service_id,
)
from .legal import (
    InvalidLegalId,
    canonical_eli,
    document_url,
    law_graph_id,
    lov_id_from_any,
    lov_id_from_eli,
    normalise_lov_id,
    section_number,
)
from .resolve_legal_ref import resolve_legal_ref, resolve_legal_refs

__all__ = [
    "InvalidId",
    "InvalidLegalId",
    "budget_id",
    "budget_id_from_post_id",
    "canonical_eli",
    "document_url",
    "kostra_id",
    "law_graph_id",
    "lov_id_from_any",
    "lov_id_from_eli",
    "normalise_lov_id",
    "region_id",
    "resolve_legal_ref",
    "resolve_legal_refs",
    "section_number",
    "service_id",
]
