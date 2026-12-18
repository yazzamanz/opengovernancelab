"""User-facing parse errors for law_graph_agent."""

from __future__ import annotations


class LawGraphError(Exception):
    """Base error with a clean message (no raw traceback needed for expected failures)."""


class InputError(LawGraphError):
    """Invalid path, encoding, archive member, or empty document."""


class ValidationError(LawGraphError):
    """Graph failed schema validation."""
