"""The committed FDK manifest must keep the emitted catalogue licence."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "derived" / "services" / "fdk_services.manifest.json"


def test_committed_fdk_manifest_licence_is_cc0_and_unverified():
    licence = json.loads(MANIFEST.read_text(encoding="utf-8"))["licence"]
    assert licence["claimed"] == "CC0-1.0"
    assert licence["verified"] is False
