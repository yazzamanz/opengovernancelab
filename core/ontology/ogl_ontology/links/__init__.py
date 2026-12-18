"""Cross-layer links between public services (Lag 3) and the law graph (Lag 1), issue #23."""

from .asserted import LINK_TYPE, PackSectionIndex, SectionIndex, link_id, resolve_asserted_link, resolve_asserted_links

__all__ = [
    "LINK_TYPE",
    "PackSectionIndex",
    "SectionIndex",
    "link_id",
    "resolve_asserted_link",
    "resolve_asserted_links",
]
