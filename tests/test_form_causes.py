"""Why a legal basis a form states is not found (issue #1273): one cause from a fixed list, from the sources the build has, and nothing guessed.

The documents are those the register stated on 30 December 2026, with what Lovdata's packs of Norsk Lovtidend say of them."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ogl_ontology.links.asserted import resolve_asserted_link
from ogl_publish.build import Build, Input
from ogl_publish.steps import formcauses as step
from ogl_publish.tables import Column, Table

from test_publish import LOVTIDEND

BRREG = dict(source="brreg-oppgaveregisteret", licence="NLOD-2.0 (not confirmed by the publisher)", licence_verified=False, attribution="Brønnøysundregistrene")
LINK = Table(name="form_link", description="l", key=("id",), columns=tuple(Column(n) for n in (
    "id", "form_id", "to_id", "to_document_id", "in_build", "target_url", "date_code_as_written", "regulation_with_the_same_number")))
DOCUMENT = Table(name="document", description="d", key=("id",), columns=(Column("id"), Column("title")))
REPEAL = Table(name="form_basis_repeal", description="r", key=("document_id",), columns=(Column("document_id"), Column("act_id"), Column("act_title")))
ORIGIN = Table(name="act_origin", description="o", key=("act_id",), columns=(Column("act_id"), Column("title")))
LOCAL_TABLE = Table(name="local_regulation", description="lr", key=("id",), columns=(Column("id"), Column("title")))

STATISTICS_1989, STATISTICS_2019 = "law:1989-06-16-54", "law:2019-06-21-32"
AMENDS_WORK_ACT = "law:2024-06-14-31"           # "Lov om endringer i arbeidsmiljøloven mv. (rammer for overtredelsesgebyr)"
LUFTFART_NO_NUMBER = "law:1993-06-11-0"         # the register writes LOV-1993-06-11
LOCAL = "forskrift:2026-02-11-216"              # a local regulation in avd. II
ANNOUNCED = "forskrift:2017-03-18-356"          # "Delegering av myndighet fra Mattilsynett til Debio etter økologiforskriften"
OLD = "law:1961-12-05-2"                        # before 2001, and no repeal was read: nothing is known
VPHL = "law:2007-06-29-876"                     # the code says law; forskrift 2007-06-29-876 is in the pack

LINKS = [
    {"id": "link:1", "form_id": "service:brreg:1", "to_document_id": STATISTICS_1989, "target_url": "https://lovdata.no/lov/1989-06-16-54", "date_code_as_written": "LOV-1989-06-16-54"},
    {"id": "link:2", "form_id": "service:brreg:1", "to_document_id": AMENDS_WORK_ACT, "target_url": "https://lovdata.no/lov/2024-06-14-31", "date_code_as_written": "LOV-2024-06-14-31"},
    {"id": "link:3", "form_id": "service:brreg:2", "to_document_id": LUFTFART_NO_NUMBER, "target_url": "https://lovdata.no/lov/1993-06-11/§4-1", "date_code_as_written": "LOV-1993-06-11"},
    {"id": "link:4", "form_id": "service:brreg:2", "to_document_id": LOCAL, "target_url": "https://lovdata.no/forskrift/2026-02-11-216", "date_code_as_written": "FOR-2026-02-11-216"},
    {"id": "link:5", "form_id": "service:brreg:3", "to_document_id": ANNOUNCED, "target_url": "https://lovdata.no/forskrift/2017-03-18-356", "date_code_as_written": "FOR-2017-03-18-356"},
    {"id": "link:6", "form_id": "service:brreg:3", "to_document_id": OLD, "target_url": "https://lovdata.no/lov/1961-12-05-2", "date_code_as_written": "LOV-1961-12-05-2"},
    {"id": "link:7", "form_id": "service:brreg:4", "to_document_id": VPHL, "target_url": "https://lovdata.no/lov/2007-06-29-876/§1-3", "date_code_as_written": "LOV-2007-06-29-876",
     "regulation_with_the_same_number": "forskrift:2007-06-29-876"},
    {"id": "link:8", "form_id": "service:brreg:4", "to_document_id": None, "target_url": None, "date_code_as_written": "LOV-2000-06-23-56-4"},
    {"id": "link:9", "form_id": "service:brreg:5", "to_document_id": None, "target_url": None, "date_code_as_written": None},
    {"id": "link:10", "form_id": "service:brreg:5", "to_id": STATISTICS_2019, "to_document_id": STATISTICS_2019, "in_build": True, "target_url": "https://lovdata.no/lov/2019-06-21-32"},
]


def made(tmp_path: Path, lovtidend: bool = True) -> Build:
    tmp_path.mkdir(parents=True, exist_ok=True)
    links = tmp_path / "form_links.jsonl"
    links.write_text("{}\n", "utf-8")
    inputs = [Input(name="form_links", path=str(links), **BRREG)]
    if lovtidend:
        origin, announced = tmp_path / "law_origin.jsonl", tmp_path / "announcements.jsonl"
        origin.write_text(json.dumps({"law": AMENDS_WORK_ACT, "changes_laws": ["law:2004-12-10-76", "law:2005-06-17-62"]}) + "\n", "utf-8")
        announced.write_text("".join(json.dumps({"type": "announcement", "act": a}) + "\n" for a in (ANNOUNCED, AMENDS_WORK_ACT)), "utf-8")
        inputs += [Input(name="law_origin", path=str(origin), **LOVTIDEND), Input(name="announcements", path=str(announced), **LOVTIDEND),
                   Input(name="repeals", path=str(announced), **LOVTIDEND), Input(name="local_regulations", path=str(announced), **LOVTIDEND)]
    build = Build(inputs)
    build.add(LINK, [{"to_id": None, "in_build": False, "regulation_with_the_same_number": None, **link} for link in LINKS])
    build.add(DOCUMENT, [{"id": STATISTICS_2019, "title": "Lov om offisiell statistikk og Statistisk sentralbyrå (statistikkloven)"},
                         {"id": "forskrift:2007-06-29-876", "title": "Forskrift til verdipapirhandelloven (verdipapirforskriften)"}])
    if lovtidend:
        build.add(REPEAL, [{"document_id": STATISTICS_1989, "act_id": STATISTICS_2019, "act_title": "Lov om offisiell statistikk og Statistisk sentralbyrå (statistikkloven)"}])
        build.add(ORIGIN, [{"act_id": AMENDS_WORK_ACT, "title": "Lov om endringer i arbeidsmiljøloven mv. (rammer for overtredelsesgebyr)"},
                           {"act_id": STATISTICS_2019, "title": "Lov om offisiell statistikk og Statistisk sentralbyrå (statistikkloven)"}])
        build.add(LOCAL_TABLE, [{"id": LOCAL, "title": "Forskrift om renovasjon, Eksempel kommune"}])
    step.run(build, {})
    assert [c for c in build.checks if not c["passed"]] == []
    return build


def test_each_basis_that_lands_on_nothing_has_the_first_cause_the_sources_show(tmp_path):
    rows = {r["link_id"]: r for r in made(tmp_path).rows("form_link_cause")}
    assert {k: r["cause"] for k, r in rows.items()} == {
        "link:1": "an_act_says_it_repeals_it", "link:2": "amending_act", "link:3": "code_without_number", "link:4": "local_regulation",
        "link:5": "announced_not_in_the_packs", "link:6": "unknown", "link:7": "code_says_law_and_a_regulation_has_this_number",
        "link:8": "citation_not_read", "link:9": "no_rule_named"}
    assert (rows["link:1"]["act_id"], rows["link:7"]["act_id"], rows["link:7"]["act_title"]) == (
        STATISTICS_2019, "forskrift:2007-06-29-876", "Forskrift til verdipapirhandelloven (verdipapirforskriften)")
    # The amending act names the laws it changes; the cause does not pick one of them for the form.
    assert (rows["link:2"]["act_title"], rows["link:2"]["changes"]) == (
        "Lov om endringer i arbeidsmiljøloven mv. (rammer for overtredelsesgebyr)", ["law:2004-12-10-76", "law:2005-06-17-62"])
    assert all(rows[k]["act_id"] is None for k in ("link:3", "link:6", "link:8", "link:9"))


def test_a_law_announced_under_a_title_of_its_own_is_not_an_amending_act(tmp_path):
    """The title says it: "Lov om endringer i …". A main law that also changes others in its last section is not one."""
    assert step._AMENDING.match("Lov om endringar i lov om pensjonstrygd for sjømenn, trygderettslova")
    assert step._AMENDING.match("Lov om midlertidige endringer i helseberedskapsloven (forlengelse)")
    assert not step._AMENDING.match("Lov om offisiell statistikk og Statistisk sentralbyrå (statistikkloven)")
    assert not step._AMENDING.match("Lov om endringsavtaler")


def test_without_norsk_lovtidend_nothing_is_said_that_only_lovtidend_shows(tmp_path):
    build = made(tmp_path, lovtidend=False)
    causes = {r["link_id"]: r["cause"] for r in build.rows("form_link_cause")}
    assert {causes[k] for k in ("link:1", "link:2", "link:4", "link:5", "link:6")} == {"unknown"}
    assert (causes["link:3"], causes["link:7"]) == ("code_without_number", "code_says_law_and_a_regulation_has_this_number")
    assert build.notes["form_link_causes"]["read"] == [] and build.tables["form_link_cause"].sources == ("form_links",)


def test_the_counts_are_by_cause_with_every_cause_named(tmp_path):
    notes = made(tmp_path).notes["form_link_causes"]
    assert (notes["links"], notes["forms"]) == (9, 5)
    assert list(notes["links_by_cause"]) == list(step.CAUSES) and sum(notes["links_by_cause"].values()) == 9
    assert notes["forms_by_cause"]["unknown"] == 1 and notes["read"] == ["announcements", "law_origin", "local_regulations", "repeals"]
    assert "repealed" not in json.dumps(made(tmp_path / "again").rows("form_link_cause"))


class NoLaws:
    def sections(self, lov_id):
        return None


@pytest.mark.parametrize("address", ["https://lovdata.no/pro/NL/lov/1999-01-15-2/§2-2", "https://www.lovdata.no/pro/NL/lov/1999-01-15-2"])
def test_an_address_in_lovdata_pro_is_read_as_the_document_it_names(address):
    """The register wrote this address for revisorloven 1999 on form NZ5; it was not read, and the basis had no document."""
    record = resolve_asserted_link({"id": "l", "service_id": "service:brreg:NZ5", "service_uri": "u", "target_url": address}, NoLaws(), laws={})
    assert (record["to_document"], record["target_status"], record["target_url"]) == ("law:1999-01-15-2", "not_in_current_pack", address)


def test_the_resolver_keeps_the_code_the_register_wrote():
    record = resolve_asserted_link({"id": "l", "service_id": "service:brreg:A1O", "service_uri": "u", "target_url": None,
                                    "date_code_as_written": "LOV-2000-06-23-56-4"}, NoLaws(), laws={})
    assert (record["date_code_as_written"], record["to_document"], record["target_status"]) == ("LOV-2000-06-23-56-4", None, "unresolved")
