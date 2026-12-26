"""Norsk Lovtidend avd. II, the local regulations (issue #276): the connector, the build step and its checks.

No network. The headers below are three real ones from Lovdata's pack lovtidend-avd2-2026.tar.bz2 as it was on
21 December 2026 (files lf-20260211-0216, lf-20260225-0291 and lf-20260108-0017), cut at the end of the header and
without the table of contents; the pack is made from them here. The law graph is the small one of test_publish,
with three of the real laws the headers name, each holding only the sections a test needs.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lovtidend import local
from lovtidend.__main__ import main, run_local
from ogl_publish.build import Build, BuildFailed, Input, NOT_PROTECTED
from ogl_publish.steps import lawgraph, localregulations

from test_publish import pack, small_graph

LILLESAND = '<header class="documentHeader" id="hode"><dl class="data-document-key-info"><dt class="legacyID">Datokode</dt><dd class="legacyID">FOR-2026-02-11-216</dd><dt class="dokid">DokumentID</dt><dd class="dokid">LTII/forskrift/2026-02-11-216</dd><dt class="dateInForce">I kraft fra</dt><dd class="dateInForce">2026-03-18</dd><dt class="changesToDocuments">Endrer</dt><dd class="changesToDocuments"><ul><li>forskrift/2018-03-14-2322</li></ul></dd><dt class="appliesTo">Gjelder for</dt><dd class="appliesTo">Lillesand kommune, Agder</dd><dt class="basedOn">Hjemmel</dt><dd class="basedOn"><ul><li>lov/2002-06-14-20/§13</li></ul></dd><dt class="dateOfPublication">Kunngjort</dt><dd class="dateOfPublication">2026-02-17 14:25</dd><dt class="journalNumber">Journal\xadnummer</dt><dd class="journalNumber">2026-0178</dd><dt class="a11yStatus">Tilgjengelighets\xadstatus</dt><dd class="a11yStatus">Mangler vurdering.</dd><dt class="title">Tittel</dt><dd class="title">Forskrift om endring i forskrift om tilsyn i bygninger, Lillesand kommune, Aust-Agder</dd><dt class="miscInformation">Annet om dokumentet</dt><dd class="miscInformation"><strong>Hjemmel:</strong> Fastsatt av Lillesand bystyre 11. februar 2026 med hjemmel i lov 14. juni 2002 nr. 20 om vern mot brann, eksplosjon og ulykker med farlig stoff og om brannvesenets redningsoppgaver (brann- og eksplosjonsvernloven) § 13 fjerde ledd.</dd><dt class="refid">RefID</dt><dd class="refid">forskrift/2026-02-11-216</dd></dl></header>'
VESTLAND = '<header class="documentHeader" id="hode"><dl class="data-document-key-info"><dt class="legacyID">Datokode</dt><dd class="legacyID">FOR-2026-02-25-291</dd><dt class="dokid">DokumentID</dt><dd class="dokid">LTII/forskrift/2026-02-25-291</dd><dt class="dateInForce">I kraft frå</dt><dd class="dateInForce">2026-02-25</dd><dt class="appliesTo">Gjeld for</dt><dd class="appliesTo">Askvoll, Aurland, Bremanger, Fjaler, Gloppen, Gulen, Hyllestad, Høyanger, Kinn, Luster, Lærdal, Stad, Sogndal, Solund, Sunnfjord, Stryn, Vik og Årdal kommunar, Vestland</dd><dt class="basedOn">Heimel</dt><dd class="basedOn"><ul><li>lov/1992-06-26-87/§5</li><li>forskrift/1992-12-11-1050</li></ul></dd><dt class="dateOfPublication">Kunngjort</dt><dd class="dateOfPublication">2026-02-27 13:10</dd><dt class="journalNumber">Journal\xadnummer</dt><dd class="journalNumber">2026-0236</dd><dt class="a11yStatus">Tilgjengelegheits\xadstatus</dt><dd class="a11yStatus">Mangler vurdering.</dd><dt class="title">Tittel</dt><dd class="title">Forskrift om forsøksordning om vertskommunesamarbeid på arkivområdet, Askvoll, Aurland, Bremanger, Fjaler, Gloppen, Gulen, Hyllestad, Høyanger, Kinn, Luster, Lærdal, Stad, Sogndal, Solund, Sunnfjord, Stryn, Vik og Årdal kommunar, Vestland</dd><dt class="miscInformation">Anna om dokumentet</dt><dd class="miscInformation"><strong>Heimel:</strong> Fastsett av Vestland fylkesting 9. desember 2025, Askvoll kommunestyre 26. november 2025, Aurland kommunestyre 18. desember 2025, Bremanger kommunestyre 18. desember 2025, Fjaler kommunestyre 20. november 2025, Gloppen 17. desember 2025, Gulen kommunestyre 11. desember 2025, Hyllestad kommunestyre 22. januar 2026, Høyanger kommunestyre 11. desember 2025, Kinn kommunestyre 16. desember 2025, Luster kommunestyre 27. november 2025, Lærdal kommunestyre 18. desember 2025, Stad kommunestyre 12. desember 2025, Sogndal kommunestyre 27. november 2025, Solund kommunestyre 11. desember 2025, Sunnfjord kommunestyre 20. november 2025, Stryn kommunestyre 13. november 2025, Vik kommunestyre 18. desember 2025 og Årdal kommunestyre 18. desember 2025 med heimel i lov 26. juni 1992 nr. 87 om forsøk i offentlig forvaltning (forsøksloven). Stadfesta av Kommunal- og distriktsdepartementet 25. februar 2026 med heimel i lov 26. juni 1992 nr. 87 om forsøk i offentlig forvaltning (forsøksloven) § 5, jf. delegeringsvedtak 11. desember 1992 nr. 1050.</dd><dt class="refid">RefID</dt><dd class="refid">forskrift/2026-02-25-291</dd></dl></header>'
VEGDIREKTORATET = '<header class="documentHeader" id="hode"><dl class="data-document-key-info"><dt class="legacyID">Datokode</dt><dd class="legacyID">FOR-2026-01-08-17</dd><dt class="dokid">DokumentID</dt><dd class="dokid">LTII/forskrift/2026-01-08-17</dd><dt class="dateInForce">I kraft fra</dt><dd class="dateInForce">2026-01-08</dd><dt class="changesToDocuments">Endrer</dt><dd class="changesToDocuments"><ul><li>forskrift/2016-12-16-1594</li><li>forskrift/2017-12-11-1986</li></ul></dd><dt class="appliesTo">Gjelder for</dt><dd class="appliesTo">Bergen og Oslo kommunar, Vestland, Oslo og Akershus</dd><dt class="basedOn">Hjemmel</dt><dd class="basedOn"><ul><li>lov/1963-06-21-23/§27</li><li>forskrift/2025-12-08-2437</li></ul></dd><dt class="dateOfPublication">Kunngjort</dt><dd class="dateOfPublication">2026-01-09 14:15</dd><dt class="journalNumber">Journal\xadnummer</dt><dd class="journalNumber">2026-0028</dd><dt class="a11yStatus">Tilgjengelighets\xadstatus</dt><dd class="a11yStatus">Mangler vurdering.</dd><dt class="title">Tittel</dt><dd class="title">Forskrift om endring i forskrift om mellombelse auka bompengetakstar i Oslo og forskrift om mellombelse auka bompengetakstar i Bergen kommune, Hordaland</dd><dt class="miscInformation">Annet om dokumentet</dt><dd class="miscInformation"><strong>Heimel:</strong> Fastsett av Statens vegvesen Vegdirektoratet 8. januar 2026 med heimel i lov 21. juni 1963 nr. 23 om vegar (veglova) § 27 tredje ledd og delegeringsvedtak 8. desember 2025 nr. 2437.</dd><dt class="refid">RefID</dt><dd class="refid">forskrift/2026-01-08-17</dd></dl></header>'

KGL_RES = ("Hjemmel: Fastsatt ved kgl.res. 23. januar 2026 med hjemmel i lov 22. juni 2018 nr. 83 om kommuner og fylkeskommuner "
           "(kommuneloven) § 3-1. Fremmet av Kommunal- og distriktsdepartementet.")


def page(header: str) -> str:
    return f'<!DOCTYPE html><html lang="nb"><head><title>t</title></head><body>{header}<main class="documentBody"></main></body></html>'


FILES = {"ltii/2026/lf-20260211-0216.xml": page(LILLESAND), "ltii/2026/lf-20260225-0291.xml": page(VESTLAND),
         "ltii/2026/lf-20260108-0017.xml": page(VEGDIREKTORATET)}


def record(name: str) -> dict:
    return local.read(name, FILES[name])


def test_a_regulation_a_kommune_made_is_tied_to_the_kommune_gjelder_for_names():
    r = record("ltii/2026/lf-20260211-0216.xml")
    assert (r["id"], r["legacy_id"], r["dokid"], r["date"]) == ("forskrift:2026-02-11-216", "FOR-2026-02-11-216", "LTII/forskrift/2026-02-11-216", "2026-02-11")
    assert r["title"] == "Forskrift om endring i forskrift om tilsyn i bygninger, Lillesand kommune, Aust-Agder"
    assert (r["issued_by"], r["issuer_level"], r["kommune_name"], r["kommune_county"]) == ("Lillesand bystyre", "kommune", "Lillesand", "Agder")
    assert r["applies_to"] == "Lillesand kommune, Agder" and r["published"] == "2026-02-17 14:25" and r["date_in_force_raw"] == "2026-03-18"
    assert r["legal_basis"] == [{"href": "lov/2002-06-14-20/§13", "read": True, "document": "law:2002-06-14-20", "section_number": "13"}]
    assert r["legal_basis_text"].startswith("Fastsatt av Lillesand bystyre 11. februar 2026 med hjemmel i lov 14. juni 2002 nr. 20")
    assert r["changes_documents"] == ["forskrift/2018-03-14-2322"]


def test_a_regulation_for_several_kommuner_names_no_kommune_and_its_first_body_is_the_fylkeskommune():
    r = record("ltii/2026/lf-20260225-0291.xml")
    assert (r["issued_by"], r["issuer_level"], r["kommune_name"]) == ("Vestland fylkesting", "fylkeskommune", None)
    assert [(b["document"], b["section_number"]) for b in r["legal_basis"]] == [("law:1992-06-26-87", "5"), ("forskrift:1992-12-11-1050", None)]


def test_a_regulation_a_state_body_made_has_no_level_and_no_kommune():
    r = record("ltii/2026/lf-20260108-0017.xml")
    assert (r["issued_by"], r["issuer_level"], r["kommune_name"]) == ("Statens vegvesen Vegdirektoratet", None, None)
    assert r["applies_to"] == "Bergen og Oslo kommunar, Vestland, Oslo og Akershus"


@pytest.mark.parametrize("words, level", [
    ("Ullensaker herredstyre", "kommune"), ("Kvam heradsstyre", "kommune"), ("byrådet i Oslo kommune", "kommune"),
    ("Vestland fylkeskommune", "fylkeskommune"), ("Akershus fylkesting", "fylkeskommune"),
    ("Fylkesmannen i Nordland", None), ("Statsforvalteren i Agder", None), ("Kommunal- og distriktsdepartementet", None), (None, None),
    # Real words from the packs: a body of the state named first, and one that only a kommune's officer is named with.
    ("Fylkesmannen i Hedmark og Hedmark Fylkeskommune", None),
    ("Fylkesmannen i Oslo og Akershus, Fylkesmannen i Østfold, Akershus fylkeskommune og Østfold fylkeskommune", None),
    ("smittevernlegen i samråd med KKL i Bjørnafjorden kommune", "kommune"),
])
def test_the_level_is_set_only_when_the_words_name_a_body_of_a_kommune_or_fylkeskommune(words, level):
    assert local.level(words) == level


# lf-20210301-0608 from lovtidend-avd2-2001-2025 (26 December 2026), its header cut to the fields read here.
STATE_WITH_ADVICE = '<header class="documentHeader" id="hode"><dl class="data-document-key-info"><dt class="legacyID">Datokode</dt><dd class="legacyID">FOR-2021-03-01-608</dd><dt class="dokid">DokumentID</dt><dd class="dokid">LTII/forskrift/2021-03-01-608</dd><dt class="appliesTo">Gjelder for</dt><dd class="appliesTo">Rendalen og Åmot kommuner, Innlandet</dd><dt class="miscInformation">Annet om dokumentet</dt><dd class="miscInformation"><strong>Hjemmel:</strong> Fastsatt av Statsforvalteren i Innlandet i samråd med Innlandet fylkeskommune 1. mars 2021 med hjemmel i forskrift 26. juni 2009 nr. 851 om fiske etter innlandsfisk mv. og fangst av kreps (innlandsfiskeforskriften) § 4, jf. lov 15. mai 1992 nr. 47 om laksefisk og innlandsfisk mv. (lakse- og innlandsfiskloven) § 34.</dd></dl></header>'


def test_a_regulation_a_state_body_made_after_asking_a_fylkeskommune_is_not_counted_to_the_fylkeskommune():
    r = local.read("ltii/2021/lf-20210301-0608.xml", page(STATE_WITH_ADVICE))
    assert r["issued_by"] == "Statsforvalteren i Innlandet i samråd med Innlandet fylkeskommune"  # as written, both of them
    assert (r["issuer_level"], r["kommune_name"]) == (None, None)


def test_a_regulation_made_by_royal_decree_has_no_issuer_read():
    assert local.issuer(KGL_RES) is None
    assert local.issuer("Fastsett av Sogn og Fjordane fylkeskommune med heimel i forskrift 3. mai 2004 nr. 1") == "Sogn og Fjordane fylkeskommune"


def test_a_link_of_another_shape_is_kept_and_names_nothing():
    assert local.basis("forskrift/2004-06-01-931/kap15") == {"href": "forskrift/2004-06-01-931/kap15", "read": False, "document": None, "section_number": None}
    assert local.basis("lov/1999-07-02-63/§2-1a")["section_number"] == "2-1a"
    assert local.basis("lov/1965-06-18")["document"] == "law:1965-06-18-0"


def test_the_connector_writes_one_record_per_regulation_and_a_manifest(tmp_path):
    packed = pack(tmp_path / "lovtidend-avd2-2026.tar.bz2", FILES)
    manifest = run_local(tmp_path / "out", [packed], "2026-12-21T00:00:00Z")
    rows = [json.loads(line) for line in (tmp_path / "out" / "local_regulations.jsonl").read_text("utf-8").splitlines()]
    assert manifest["ok"] and manifest["regulations"] == 3 and [r["id"] for r in rows] == sorted(r["id"] for r in rows)
    assert manifest["by_issuer_level"] == {"None": 1, "fylkeskommune": 1, "kommune": 1} and manifest["with_one_kommune_named"] == 1
    assert manifest["licence"]["verified"] is False and manifest["licence"]["claimed"] == "NLOD 2.0"
    assert rows[0]["provenance"]["source_url"] == "https://api.lovdata.no/v1/publicData/get/lovtidend-avd2-2026.tar.bz2"
    assert json.loads((tmp_path / "out" / "local_regulations.manifest.json").read_text("utf-8"))["ok"] is True


def test_the_same_regulation_in_two_packs_fails_and_an_unreadable_pack_writes_nothing(tmp_path):
    one = pack(tmp_path / "a.tar.bz2", FILES)
    two = pack(tmp_path / "b.tar.bz2", {"ltii/2026/lf-20260211-0216.xml": FILES["ltii/2026/lf-20260211-0216.xml"]})
    assert main(["local", "--pack", str(one), "--pack", str(two), "--out", str(tmp_path / "out")]) == 1
    assert json.loads((tmp_path / "out" / "local_regulations.manifest.json").read_text("utf-8"))["failures"] == ["duplicate_ids"]
    broken = tmp_path / "broken.tar.bz2"
    broken.write_bytes(b"not a pack")
    assert main(["local", "--pack", str(broken), "--out", str(tmp_path / "nothing")]) == 2
    assert not (tmp_path / "nothing").exists()


def test_a_file_without_a_regulation_id_stops_the_connector(tmp_path):
    bad = pack(tmp_path / "bad.tar.bz2", {"ltii/2026/lf-x.xml": page(LILLESAND.replace("FOR-2026-02-11-216", "LOV-2026-02-11-216"))})
    assert main(["local", "--pack", str(bad), "--out", str(tmp_path / "out")]) == 2


# The step. Three of the real laws the headers name, with the sections a test needs: § 13 of brann- og
# eksplosjonsvernloven, § 5 of forsøksloven, and § 1 of veglova (not § 27, which the header names).
LAWS = {"2002-06-14-20": ("Lov om vern mot brann, eksplosjon og ulykker med farlig stoff og om brannvesenets redningsoppgaver", "13", "kapittel-3-paragraf-1"),
        "1992-06-26-87": ("Lov om forsøk i offentlig forvaltning", "5", "paragraf-5"),
        "1963-06-21-23": ("Veglov", "1", "kapittel-1-paragraf-1")}


def graph() -> dict:
    g = small_graph()
    for lov_id, (title, number, anchor) in LAWS.items():
        g["nodes"] += [{"id": f"law:{lov_id}", "type": "law", "title": title, "lov_id": lov_id},
                       {"id": f"chapter:{lov_id}:0", "type": "chapter", "law_id": f"law:{lov_id}", "number": "0", "title": "Uten kapittel"},
                       {"id": f"section:{lov_id}:{anchor}", "type": "section", "law_id": f"law:{lov_id}", "chapter_id": f"chapter:{lov_id}:0",
                        "number": number, "title": None, "status": "in_force"}]
    return g


LOVTIDEND_II = dict(source="lovdata-lovtidend", licence="NLOD-2.0 (not stated for these files by the publisher)", licence_verified=False,
                    attribution="Kilde: Lovdata, Norsk Lovtidend avd. II", reuse_basis=NOT_PROTECTED)


def make(tmp_path: Path, records: list[dict] | None = None, law_graph: dict | None = None) -> Build:
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "graph.json").write_text(json.dumps(law_graph or graph()), "utf-8")
    if records is None:
        run_local(tmp_path / "lt", [pack(tmp_path / "lovtidend-avd2-2026.tar.bz2", FILES)], "2026-12-21T00:00:00Z")
        path = tmp_path / "lt" / "local_regulations.jsonl"
    else:
        path = tmp_path / "local_regulations.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in records), "utf-8")
    lovdata = dict(source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="Lovdata, NLOD 2.0")
    build = Build([Input(name="law_graph", path=str(tmp_path / "graph.json"), **lovdata),
                   Input(name="laws_pack", path=str(tmp_path / "graph.json"), **lovdata),
                   Input(name="regulations_pack", path=str(tmp_path / "graph.json"), **lovdata),
                   Input(name=localregulations.INPUT, path=str(path), **LOVTIDEND_II, content_sha256=localregulations.records_sha256(path),
                         sha256_covers=localregulations.COVERS)])
    lawgraph.run(build, {})
    localregulations.run(build, {})
    return build


@pytest.fixture(autouse=True)
def few(monkeypatch):
    monkeypatch.setattr(localregulations, "FEWEST_REGULATIONS", 3)   # the bound is for the two packs whole


def failed(build: Build) -> list[str]:
    return [c["check"] for c in build.checks if not c["passed"]]


def test_each_link_of_the_legal_basis_is_set_on_the_section_of_the_build_it_names(tmp_path):
    build = make(tmp_path)
    assert failed(build) == []
    placed = {(b["regulation_id"], b["href"]): (b["placed"], b["section_id"]) for b in build.rows("local_regulation_basis")}
    assert placed == {
        ("forskrift:2026-02-11-216", "lov/2002-06-14-20/§13"): ("section", "section:2002-06-14-20:kapittel-3-paragraf-1"),
        ("forskrift:2026-02-25-291", "lov/1992-06-26-87/§5"): ("section", "section:1992-06-26-87:paragraf-5"),
        ("forskrift:2026-02-25-291", "forskrift/1992-12-11-1050"): ("not_in_build", None),
        ("forskrift:2026-01-08-17", "lov/1963-06-21-23/§27"): ("no_such_section", None),
        ("forskrift:2026-01-08-17", "forskrift/2025-12-08-2437"): ("not_in_build", None),
    }
    rows = {r["id"]: r for r in build.rows("local_regulation")}
    assert (rows["forskrift:2026-02-11-216"]["kommune_name"], rows["forskrift:2026-02-11-216"]["bases_on_a_section"]) == ("Lillesand", 1)
    assert rows["forskrift:2026-01-08-17"]["bases"] == 2 and rows["forskrift:2026-01-08-17"]["bases_on_a_section"] == 0
    assert build.notes["local_regulations"]["sections_with_a_local_regulation"] == 2
    assert build.input(localregulations.INPUT).as_of == "2026-02-25" and build.input(localregulations.INPUT).licence_verified is False


def test_no_column_calls_a_regulation_repealed_or_ranks_it():
    names = {c.name for t in localregulations.TABLES for c in t.columns}
    assert not names & {"status", "repealed", "in_force", "valid_to", "rank", "score"}


def test_the_build_is_written_and_the_tables_reach_the_manifest(tmp_path):
    folder = make(tmp_path).write(tmp_path / "builds")
    manifest = json.loads((folder / "build.json").read_text("utf-8"))
    tables = {t["table"]: t for t in manifest["tables"]}
    assert tables["local_regulation"]["rows"] == 3 and tables["local_regulation_basis"]["rows"] == 5
    assert next(i for i in manifest["inputs"] if i["name"] == "local_regulations")["licence_verified"] is False


def test_a_link_with_two_sections_of_the_same_number_names_neither(tmp_path):
    g = graph()
    fifth = next(n for n in g["nodes"] if n["id"] == "section:1992-06-26-87:paragraf-5")
    g["nodes"].append(dict(fifth, id="section:1992-06-26-87:vedlegg-1-paragraf-5"))   # an annex that starts again at § 1
    build = make(tmp_path, law_graph=g)
    placed = {b["href"]: (b["placed"], b["section_id"]) for b in build.rows("local_regulation_basis")}
    assert placed["lov/1992-06-26-87/§5"] == ("several_sections", None) and failed(build) == []


def test_a_letter_in_a_section_number_is_read_alike_in_upper_and_lower_case(tmp_path):
    g = graph()
    next(n for n in g["nodes"] if n["id"] == "section:1963-06-21-23:kapittel-1-paragraf-1")["number"] = "27A"
    link = local.basis("lov/1963-06-21-23/§27a")   # as a header writes it
    others = [dict(base_record(), id=f"forskrift:2026-02-11-{n}") for n in (1, 2)]
    build = make(tmp_path, [base_record(legal_basis=[link]), *others], law_graph=g)
    row = next(b for b in build.rows("local_regulation_basis") if b["href"] == link["href"])
    assert (row["placed"], row["section_id"], row["section_number"]) == ("section", "section:1963-06-21-23:kapittel-1-paragraf-1", "27a")


def base_record(**more) -> dict:
    r = record("ltii/2026/lf-20260211-0216.xml")
    r["provenance"] = {"file": "ltii/2026/lf-20260211-0216.xml", "pack": "lovtidend-avd2-2026.tar.bz2"}
    return {**r, **more}


@pytest.mark.parametrize("change, check", [
    ({"id": "forskrift:1999-02-11-216", "date": "1999-02-11"}, "local regulations: every id is a regulation's, dated 2001 or later, and agrees with its date"),
    ({"issuer_level": "kommune", "issued_by": None}, "local regulations: a level is kommune or fylkeskommune, and only where the header names who made it"),
    ({"issuer_level": "stat"}, "local regulations: a level is kommune or fylkeskommune, and only where the header names who made it"),
    ({"issuer_level": "fylkeskommune"}, "local regulations: a kommune is named only for a regulation a kommune body made"),
    ({"provenance": {}}, "local regulations: every row names the file and pack it was read from"),
])
def test_a_row_that_breaks_a_rule_stops_the_build(tmp_path, change, check):
    others = [dict(base_record(), id=f"forskrift:2026-02-11-{n}", legacy_id=f"FOR-2026-02-11-{n}") for n in (1, 2)]
    build = make(tmp_path, [base_record(**change), *others])
    assert check in failed(build)
    with pytest.raises(BuildFailed):
        build.write(tmp_path / "builds")


def test_too_few_regulations_stop_the_build(tmp_path, monkeypatch):
    monkeypatch.setattr(localregulations, "FEWEST_REGULATIONS", 20_000)
    assert "local regulations: the packs of Lovtidend avd. II were read whole" in failed(make(tmp_path))
