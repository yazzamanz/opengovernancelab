"""The topics a member of a kommunestyre can choose, and which of SSB's key figures belong to each.

``data/topics.csv`` is this project's own division: KOSTRA functions and laws put under words people use. ``data/topic_figures.csv`` names
the figures of each topic, with the cell they stand in at SSB (``table:contents``, and ``:VARIABLE=value`` for each variable the table has of
its own), our words for them, and the lowest and highest value that can be right. ``share_of`` names a second cell of the same table: the figure
is then the first as a percentage of the second, worked out here. A share of children above 100 per cent is a fault in what was reported, and is told of as one, never compared.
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
    choice: tuple[tuple[str, str], ...] = ()   # the table's own variables, and the value of each
    share_of: str | None = None   # the cell this project divides by, for a percentage
    share_choice: tuple[tuple[str, str], ...] = ()

    @property
    def table(self) -> str:
        return self.cell.split(":")[0]

    @property
    def contents(self) -> list[str]:
        """SSB's code for the figure, and for what it is divided by where that is another."""
        return sorted({cell.split(":")[1] for cell in (self.cell, self.share_of) if cell})

    @property
    def choices(self) -> dict[str, list[str]]:
        """Every value of the table's own variables the figure is made of."""
        return {name: sorted({value for n, value in (*self.choice, *self.share_choice) if n == name}) for name, _ in self.choice}

    def possible(self, value: float) -> bool:
        return (self.least is None or value >= self.least) and (self.most is None or value <= self.most)


def load_topics() -> list[Topic]:
    return [Topic(r["id"], r["label_nb"], r["covers_nb"], tuple(r["functions"].split()), tuple(r["laws"].split()), r["service_area"] or None) for r in _rows("topics.csv")]


def _cell(text: str) -> tuple[str, tuple[tuple[str, str], ...]]:
    """``12143:KOSbelopbrinv0000:KOKartkap0000=56`` as the connector's id for it (``12143:KOSbelopbrinv0000:56``) and the choices."""
    table, contents, *chosen = text.split(":")
    choice = tuple(sorted((name, value) for name, _, value in (c.partition("=") for c in chosen)))
    return ":".join([table, contents, *(value for _, value in choice)]), choice


def load_figures() -> list[Figure]:
    number = lambda text: float(text) if text else None  # noqa: E731
    cells = {text: _cell(text) for r in _rows("topic_figures.csv") for text in (r["cell"], r["share_of"]) if text}
    return [Figure(r["id"], r["topic"], cells[r["cell"]][0], r["label_nb"], r["unit_nb"], int(r["decimals"]), number(r["least"]), number(r["most"]),
                   r["zero_is_missing"] == "yes", int(r["per_residents"]) if r["per_residents"] else None,
                   cells[r["cell"]][1], *(cells[r["share_of"]] if r["share_of"] else (None, ()))) for r in _rows("topic_figures.csv")]
