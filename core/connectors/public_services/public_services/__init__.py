"""Public service catalogue connector (Open Governance Lab, issue #6 / E2-01).

Country-neutral core (``model``) plus one module per source (``sources``).
"""

__version__ = "0.3.0"

from .model import (  # noqa: E402
    CONNECTOR_VERSION,
    SourceProfile,
    Term,
    TooManyTriples,
    build_records,
    run,
    to_ntriples,
    validate,
)

__all__ = [
    "CONNECTOR_VERSION",
    "SourceProfile",
    "Term",
    "TooManyTriples",
    "build_records",
    "run",
    "to_ntriples",
    "validate",
    "__version__",
]
