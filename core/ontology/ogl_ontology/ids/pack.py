"""What the header of each document in Lovdata's open packs says: its id, its ELI, its title and its short title (issue #1589).

A caller that has the pack reads the laws in force from it. The lists in ``public_services/reference`` are made with the same
reader and are for a caller that has no pack; they are from one day, and a law repealed since is still in them.
"""

from __future__ import annotations

import html
import re
import tarfile
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path

DOKID = re.compile(r'<dd class="dokid">NL/lov/([^<]+)</dd>')
ELI = re.compile(r'<dd class="eli">([^<]+)</dd>')
TITLE = re.compile(r'<dd class="title">(.*?)</dd>', re.DOTALL)
SHORT_TITLE = re.compile(r'<dd class="titleShort">(.*?)</dd>', re.DOTALL)


def text_of(match: re.Match[str] | None) -> str | None:
    """The header field as plain text: tags dropped, entities read, one space between words."""
    if not match:
        return None
    text = html.unescape(re.sub(r"<[^>]+>", "", match.group(1)))
    return re.sub(r"\s+", " ", text).strip() or None


def heads(pack: Path) -> Iterator[str]:
    """The whole header of each file in the pack, up to ``</header>``. A document issued under many sections, or one that
    changes many acts, can have its title 13 000 bytes in (issues #319, #322). A file without the tag is given whole."""
    with tarfile.open(pack) as archive:
        for member in archive:
            if member.isfile():
                yield archive.extractfile(member).read().partition(b"</header>")[0].decode("utf-8", "replace")


@lru_cache(maxsize=2)
def laws_of_pack(pack: Path) -> tuple[dict[str, str | None], dict[str, dict[str, str | None]]]:
    """The laws in the pack: ``lov_id -> ELI`` as Lovdata states it, and ``lov_id -> {title, short_title}`` for ``citation.law_names``."""
    laws, names = {}, {}
    for head in heads(pack):
        if dokid := DOKID.search(head):
            eli = ELI.search(head)
            laws[dokid.group(1)] = "https://lovdata.no" + eli.group(1) if eli else None
            names[dokid.group(1)] = {"title": text_of(TITLE.search(head)), "short_title": text_of(SHORT_TITLE.search(head))}
    return laws, names
