"""The date of a Lovdata pack, read from the pack itself.

Lovdata rebuilds its public packs every night under the same file name. The
checksum says which pack was read; it does not say how old the law data is.
Every file in a pack carries the time Lovdata last wrote it, and the newest
of those times is when the pack was last changed. For the laws pack pinned
on 16 December 2026 that is 02:31:31 UTC, and Lovdata's list of packs
(``https://api.lovdata.no/v1/publicData/list``) gave ``lastModified``
02:31:00 the same day.
"""

from __future__ import annotations

import tarfile
from datetime import datetime, timezone
from pathlib import Path


def pack_date(pack: Path) -> str | None:
    """Time of the newest file in the pack, as ``YYYY-MM-DDTHH:MM:SSZ``. None for a pack without files."""
    with tarfile.open(pack) as archive:
        times = [member.mtime for member in archive if member.isfile()]
    if not times:
        return None
    return datetime.fromtimestamp(max(times), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
