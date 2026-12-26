"""ROBEK: the state's register of kommuner whose budget and loans it controls, because their economy is out of balance.

The register is the ministry's (KDD), and kommuneloven § 28-2 says it is open to all. regjeringen.no turns programs away, so the list is
kept in the repository, ``core/publish/sources/robek.json``: which edition it is, where it was read, and the kommuner in it. For some of them
the statsforvalter has published the notice, with the letter of § 28-1 it rests on. A new edition is a new version of that file.

**The day is part of the fact.** A kommune is never said to be in or out of the register without it. What the law says is not typed in here:
the sections are looked up in the build, and the limit for overspending is used only while § 28-1 still states it in those words.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from ..build import Build
from ..tables import Column, Table

INPUT = "robek"
FILE = Path(__file__).resolve().parents[2] / "sources" / "robek.json"
SOURCE = "kdd-robek"
ATTRIBUTION = "Kilde: Kommunal- og distriktsdepartementet, ROBEK, lest fra KommuneRadars kopi, og statsforvalternes meldinger om innmelding."
LAW = "law:2018-06-22-83"   # kommuneloven
SECTIONS = {"conditions_section_id": "28-1", "control_section_id": "28-3", "plan_section_id": "28-4", "exit_section_id": "28-5"}
LIMIT = re.compile(r"oppsamlet merforbruk fra driftsregnskapet som er større enn tre prosent av driftsinntektene")
GROUNDS = "abcdefg"

ROBEK_REGISTER = Table(
    name="robek_register", sources=(INPUT, "law_graph"),
    description="The edition of ROBEK the build has, where it was read, and the sections of kommuneloven that say what the register means. One row.",
    key=("id",),
    columns=(
        Column("id", nullable=False), Column("as_of", nullable=False, description="the day of the edition, as the ministry's page gave it (YYYY-MM-DD)"),
        Column("listed_kommuner", "integer", nullable=False, description="how many kommuner the edition has"),
        Column("register_url", nullable=False, description="the ministry's own page"),
        Column("read_from", nullable=False, description="who published the copy that was read"), Column("read_from_url", nullable=False),
        Column("read_on", nullable=False, description="the day the copy was read"),
        Column("limit_pct", "real", description="the limit for overspending in § 28-1, in per cent of operating income; empty when the section no longer states it in the words the step knows"),
        *(Column(name, description=f"kommuneloven § {number}, when the build has it") for name, number in SECTIONS.items()),
    ))
ROBEK_KOMMUNE = Table(
    name="robek_kommune", sources=(INPUT,),
    description="A kommune in that edition of ROBEK. The notice is there for the kommuner whose statsforvalter has published it.",
    key=("region_code",),
    columns=(
        Column("region_code", nullable=False), Column("region_name", nullable=False),
        Column("grounds", "json", description="the letters of § 28-1 first paragraph the notice names; empty when no notice was found"),
        Column("notice_dated", description="the day of the notice (YYYY-MM-DD)"), Column("notice_publisher"), Column("notice_url"),
    ))
TABLES = (ROBEK_REGISTER, ROBEK_KOMMUNE)
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def _address(url: Any) -> bool:
    parts = urlsplit(url) if isinstance(url, str) else None
    return parts is not None and parts.scheme == "https" and "." in (parts.hostname or "")


def faults(source: Mapping[str, Any]) -> list[str]:
    """What is wrong with the file, in words. Empty when it can be used."""
    register, kommuner, found = source["register"], source["kommuner"], []
    if register["count"] != len(kommuner):
        found.append(f"the edition says {register['count']} kommuner and the file has {len(kommuner)}")
    found += [f"{f} is no day" for f in ("as_of", "read_on") if not _DAY.fullmatch(str(register[f]))]
    found += [f"{f} is no address" for f in ("register_url", "read_from_url") if not _address(register[f])]
    found += [f"{code} is there {n} times" for code, n in Counter(k["region_code"] for k in kommuner).items() if n > 1]
    for k in kommuner:
        notice = k.get("notice")
        if not re.fullmatch(r"\d{4}", k["region_code"]):
            found.append(f"{k['region_code']} is no number of a kommune")
        if notice and not (notice["grounds"] and set(notice["grounds"]) <= set(GROUNDS) and _DAY.fullmatch(notice["dated"]) and notice["dated"] <= register["as_of"] and _address(notice["url"])):
            found.append(f"the notice for {k['region_code']}")
    return found


def run(build: Build, options: Mapping[str, Any]) -> None:
    source = json.loads(Path(build.input(INPUT).path).read_text("utf-8"))
    wrong = faults(source)
    build.check_none("ROBEK: the file names its edition, as many kommuner as the edition has, and for each notice its letters, day and address", wrong)
    if wrong:
        return
    law = {s["number"]: s for s in build.rows("section") if s["document_id"] == LAW}
    states_limit = "28-1" in law and LIMIT.search(re.sub(r"\s+", " ", law["28-1"]["text"] or "")) is not None
    register = source["register"]
    build.add(ROBEK_REGISTER, [{
        "id": "robek", "as_of": register["as_of"], "listed_kommuner": register["count"], "register_url": register["register_url"], "read_from": register["read_from"],
        "read_from_url": register["read_from_url"], "read_on": register["read_on"], "limit_pct": 3.0 if states_limit else None,
        **{name: law[number]["id"] if number in law else None for name, number in SECTIONS.items()}}])
    build.add(ROBEK_KOMMUNE, [{
        "region_code": k["region_code"], "region_name": k["region_name"], "grounds": notice.get("grounds"), "notice_dated": notice.get("dated"),
        "notice_publisher": notice.get("publisher"), "notice_url": notice.get("url")} for k in source["kommuner"] for notice in [k.get("notice") or {}]])
    known = {r["region_code"] for r in build.rows("kommune_population")} if "kommune_population" in build.tables else set()
    build.notes["robek"] = {"as_of": register["as_of"], "kommuner": register["count"], "limit_read_in_the_law": states_limit,
                            "not_in_the_build": sorted(k["region_code"] for k in source["kommuner"] if k["region_code"] not in known)}
