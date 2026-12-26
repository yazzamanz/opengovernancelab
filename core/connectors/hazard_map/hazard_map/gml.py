"""Reading the GML that Kartverket's services and files answer with: one feature at a time, so that a large file is not held in memory."""

from __future__ import annotations

from typing import IO, Any, Iterator

from lxml import etree

GML = "{http://www.opengis.net/gml/3.2}"


def local(node: Any) -> str:
    return etree.QName(node).localname


def features(stream: IO[bytes], names: frozenset[str]) -> Iterator[Any]:
    """Every feature with one of the names. The node is emptied when the next one is asked for."""
    for _, node in etree.iterparse(stream, events=("end",), huge_tree=True, resolve_entities=False, no_network=True):
        if not isinstance(node.tag, str):
            continue
        parent = node.getparent()
        if parent is not None and local(parent) in ("member", "featureMember", "featureMembers"):
            if local(node) in names:
                yield node
            holder = parent if local(parent) != "featureMembers" else node
            holder.clear()
            while holder.getprevious() is not None:
                del holder.getparent()[0]


def word(node: Any, name: str) -> str | None:
    """The text of the first field with this local name, at any depth."""
    for child in node.iter():
        if isinstance(child.tag, str) and local(child) == name:
            return (child.text or "").strip() or None
    return None


def lines(node: Any) -> list[list[tuple[float, float]]]:
    """Every list of positions in the feature, in the order they stand: the rings of an area, or the pieces of a line."""
    out = []
    for place in node.iter(GML + "posList", GML + "pos"):
        numbers = [float(n) for n in (place.text or "").split()]
        out.append(list(zip(numbers[::2], numbers[1::2])))
    return [line for line in out if line]
