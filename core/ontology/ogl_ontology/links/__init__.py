"""Cross-layer links between public services (Lag 3) and the law graph (Lag 1), issue #23."""

from .chain import CONTEXT_TYPE, BasedOnIndex, shared_basis
from .asserted import LINK_TYPE, PackSectionIndex, SectionIndex, link_id, resolve_asserted_link, resolve_asserted_links

__all__ = [
    "CONTEXT_TYPE",
    "BasedOnIndex",
    "shared_basis",
    "LINK_TYPE",
    "PackSectionIndex",
    "SectionIndex",
    "link_id",
    "resolve_asserted_link",
    "resolve_asserted_links",
]
