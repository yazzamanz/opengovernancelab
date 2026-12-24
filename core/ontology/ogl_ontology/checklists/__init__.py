"""DiBK's national checklists for building permits, and what each wording of a legal basis in them names (issues #215, #637).

``POINTS_FILE`` is the publisher's own words, copied by ``core/ontology/lab/run_building_checklists.py copy``, with the
source, the day it was read and a checksum of each file. Nothing in it is ours.

What each wording names was read by a language model. Those readings are drafts, and stand with the other drafts in
``core/publish/drafts/model_drafts.jsonl`` as lines of kind ``checklist_reading``. ``readings_of`` puts them together again;
it opens no file, so the caller says which lines it was given.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

POINTS_FILE = Path(__file__).with_name("data") / "building_permits.json"
READING, DOUBT = "checklist_reading", "checklist_doubt"
READING_FIELDS = ("as_written", "links", "cites", "link_names")


def key(basis: Mapping[str, Any]) -> tuple[str, str | None]:
    """A basis is known by its words and its link together: the same words can have two links."""
    return basis["as_written"], basis["link"]


def readings_of(lines: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """The readings among ``lines`` of drafts, in their order, with who made them: ``{generated_by, review_status, reviewed_by, readings}``."""
    own = [line for line in lines if line.get("kind") == READING]
    made = {(line["generated_by"]["model"], line["generated_by"]["version"], line["written_on"], line["review_status"]) for line in own}
    if len(made) != 1:
        raise ValueError(f"the readings must come from one model on one day and have one review status, not {len(made)}")
    model, version, written_on, review_status = made.pop()
    return {"generated_by": {"model": model, "version": version, "date": written_on}, "review_status": review_status, "reviewed_by": None,
            "readings": [{name: line[name] for name in READING_FIELDS} for line in own]}


def readings_by_key(readings: Mapping[str, Any]) -> dict[tuple[str, str | None], dict[str, Any]]:
    return {(r["as_written"], link): r for r in readings["readings"] for link in r["links"]}
