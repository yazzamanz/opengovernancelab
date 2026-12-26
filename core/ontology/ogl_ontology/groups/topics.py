"""The topics a member of a kommunestyre can choose, and which of SSB's key figures belong to each.

``data/topics.csv`` is this project's own division: KOSTRA functions and laws put under words people use. ``data/topic_figures.csv`` names
the figures of each topic, with the cell they stand in at SSB (``table:contents``), our words for them, and the lowest and highest value
that can be right. A share of children above 100 per cent is a fault in what was reported, and is told of as one, never compared.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import _rows


@dataclass(frozen=True)
class Topic:
    id: str
    label: str
    covers: str
    functions: tuple[str, ...]
    laws: tuple[str, ...]
    service_area: str | None


@dataclass(frozen=True)
class Figure:
    id: str
    topic: str
    cell: str
    label: str
    unit: str
    decimals: int
    least: float | None
    most: float | None
    zero_is_missing: bool
    per_residents: int | None  # SSB gives a count, and this project divides it by the residents

    @property
    def table(self) -> str:
        return self.cell.split(":")[0]

    def possible(self, value: float) -> bool:
        return (self.least is None or value >= self.least) and (self.most is None or value <= self.most)


def load_topics() -> list[Topic]:
    return [Topic(r["id"], r["label_nb"], r["covers_nb"], tuple(r["functions"].split()), tuple(r["laws"].split()), r["service_area"] or None) for r in _rows("topics.csv")]


def load_figures() -> list[Figure]:
    number = lambda text: float(text) if text else None  # noqa: E731
    return [Figure(r["id"], r["topic"], r["cell"], r["label_nb"], r["unit_nb"], int(r["decimals"]), number(r["least"]), number(r["most"]),
                   r["zero_is_missing"] == "yes", int(r["per_residents"]) if r["per_residents"] else None) for r in _rows("topic_figures.csv")]
