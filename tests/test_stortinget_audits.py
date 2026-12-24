"""Riksrevisjonen's findings as Stortinget's recommendations give them (issue #634). No network: the texts are made up in the shape of the real ones."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from stortinget import audits
from stortinget.__main__ import AUDITS_FILE, run_audits
from stortinget.recommendations import NotRead

HOD, OED = "Helse- og omsorgsdepartementet", "Olje- og energidepartementet"


def text(*, assessment: str = f"Det er kritikkverdig at {HOD} ikke har fulgt opp.", title: str = "Riksrevisjonens undersøkelse av prøver, Dokument 3:7 (2025–2026)", more: str = "") -> bytes:
    return f"""<Innstilling><Kapittel><Tittel>{title}</Tittel>
      <Seksjon><Tittel>Innledning</Tittel><A>Bakgrunnen er lang.</A></Seksjon>
      <Seksjon><Tittel>Konklusjoner</Tittel><Liste><Pkt><A>Prøvene tar for lang tid.</A></Pkt><Pkt><A>Ingen har over\u00adsikt.</A></Pkt></Liste></Seksjon>
      <Seksjon><Tittel>Overordnet vurdering</Tittel><A>Mye er gjort. {assessment} Resten går bra.</A></Seksjon>
      <Seksjon><Tittel>Anbefalinger</Tittel><A>Riksrevisjonen anbefaler departementet å:</A><Liste><Pkt><A>følge med på ventetiden</A></Pkt></Liste></Seksjon>
      <Seksjon><Tittel>Komiteens merknader</Tittel><A>Komiteen mener det er sterkt kritikkverdig.</A></Seksjon></Kapittel>{more}</Innstilling>""".encode()


def test_only_the_audits_own_words_are_kept_and_not_the_committees():
    found = audits.read(text(), 7, "2025-2026")
    assert found["conclusions"] == ["Prøvene tar for lang tid.", "Ingen har oversikt."]
    assert found["graded_sentences"] == [f"Det er kritikkverdig at {HOD} ikke har fulgt opp."] and found["grades"] == ["kritikkverdig"]
    assert found["advice"] == [{"kind": "paragraph", "text": "Riksrevisjonen anbefaler departementet å:"}, {"kind": "item", "text": "følge med på ventetiden"}]
    assert (found["ministries"], found["ministries_from"]) == ([HOD], "findings")


def test_the_strongest_grade_is_not_also_the_one_below_it_and_an_old_name_is_todays():
    found = audits.read(text(assessment=f"Det er sterkt kritikkverdig at {OED} ventet."), 7, "2025-2026")
    assert found["grades"] == ["sterkt kritikkverdig"] and found["ministries"] == ["Energidepartementet"]
    assert audits.read(text(assessment="Dette er ikke tilfredsstillende."), 7, "2025-2026")["grades"] == ["ikke tilfredsstillende"]


def test_two_audits_in_one_recommendation_are_kept_apart():
    other = text(title="Riksrevisjonens undersøkelse av veier, Dokument 3:8 (2025–2026)", assessment="Det er sterkt kritikkverdig at Samferdselsdepartementet ventet.").decode()
    both = text(more=other.removeprefix("<Innstilling>").removesuffix("</Innstilling>"))
    assert audits.read(both, 7, "2025-2026")["ministries"] == [HOD]
    assert audits.read(both, 8, "2025-2026")["ministries"] == ["Samferdselsdepartementet"] and audits.read(both, 8, "2025-2026")["grades"] == ["sterkt kritikkverdig"]


def test_an_answer_that_is_not_a_recommendation_is_not_read():
    for body in (b"<html/>", b"no xml"):
        with pytest.raises(NotRead):
            audits.read(body, 7, "2025-2026")


CASES = [{"id": 1, "korttittel": "Prøver", "henvisning": "Dokument 3:7 (2025-2026), Innst. 40 S (2025-2026)"}, {"id": 2, "korttittel": "Venter", "henvisning": "Dokument 3:9 (2025-2026)"},
         {"id": 3, "korttittel": "Samlet rapport", "henvisning": "Dokument 3:2 (2025-2026), Innst. 41 S (2025-2026)"}, {"id": 4, "korttittel": "En lov", "henvisning": "Prop. 1 L (2025-2026)"}]


def source(address: str) -> bytes:
    asked = {k: v[0] for k, v in parse_qs(urlparse(address).query).items()}
    if "publikasjonid" in asked:
        assert asked["publikasjonid"] == "inns-202526-040s"
        return text()
    return json.dumps({"saker_liste": CASES if asked["sesjonid"] == "2025-2026" else []}).encode()


def test_an_audit_the_committee_has_not_finished_and_a_yearly_one_are_listed_without_findings(tmp_path: Path):
    manifest = run_audits(tmp_path, newest=2025, get=source, retrieved_at="2026-12-24T12:00:00Z", pause=0, fewest=3)
    rows = {r["case_id"]: r for r in map(json.loads, (tmp_path / AUDITS_FILE).read_text("utf-8").splitlines())}
    assert manifest["ok"] and (manifest["listed"], manifest["read"], manifest["waiting_for_the_committee"]) == (3, 1, 1) and set(rows) == {1, 2, 3}
    assert rows[1]["read"] and rows[1]["recommendation_url"] and rows[1]["document_url"].endswith("/2025-2026/dok3-202526/dok3-202526-007/")
    assert not any(rows[n][part] for n in (2, 3) for part in ("read", "conclusions", "grades", "advice", "ministries")) and rows[3]["yearly"]


def test_too_few_audits_is_a_failed_run(tmp_path: Path):
    manifest = run_audits(tmp_path, newest=2025, get=source, retrieved_at="2026-12-24T12:00:00Z", pause=0)
    assert not manifest["ok"] and manifest["failures"][0].startswith("too_few_audits_listed")
