"""FDK public service connector (Open Governance Lab, issue #6 / E2-01)."""

from .connector import (
    CONNECTOR_VERSION,
    ENDPOINT,
    build_records,
    parse_lovdata_url,
    run,
    service_id,
    to_ntriples,
    validate,
)

__all__ = [
    "CONNECTOR_VERSION",
    "ENDPOINT",
    "build_records",
    "parse_lovdata_url",
    "run",
    "service_id",
    "to_ntriples",
    "validate",
]
