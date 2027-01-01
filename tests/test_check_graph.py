"""The check of the law graph that a build runs on whatever packs it read (scripts/check_graph.py)."""

from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

import pytest

from test_publish import LAW_FILE, REG_FILE, pack

ROOT = Path(__file__).resolve().parents[1]


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


check_graph = load("check_graph", ROOT / "scripts" / "check_graph.py")
build = load("build_corpus_graph_for_check", ROOT / "core" / "agents" / "law_graph_agent" / "benchmarks" / "build_corpus_graph.py")


@pytest.fixture
def graph(tmp_path, monkeypatch):
    monkeypatch.setattr(check_graph, "FEWEST_DOCUMENTS", 2)
    monkeypatch.setattr(check_graph, "FEWEST_SECTIONS", 3)
    # The bounds and names below are for Lovdata's packs; the small graph of the tests has its own.
    monkeypatch.setattr(check_graph, "NAMED_LAWS", {})
    monkeypatch.setattr(check_graph, "MUST_HAVE_TEXT", ("law:2001-01-01-1", "1", "prøveloven § 1"))
    monkeypatch.setattr(check_graph, "LEAST_SHARE_LANDING", 0.0)
    return build.build_corpus_graph(pack(tmp_path / "laws.tar.bz2", {"nl/nl-20010101-001.xml": LAW_FILE}),
                                    pack(tmp_path / "regs.tar.bz2", {"sf/sf-20020202-0002.xml": REG_FILE}))


def test_a_sound_graph_passes_and_says_what_it_saw(graph):
    failed, seen = check_graph.check(graph)
    assert failed == [] and seen["documents"] == 2 and seen["sections"] == 3 and seen["laws"] == 1


def test_a_graph_without_the_ministries_is_stopped(graph):
    """Lovdata's header names one on nearly every document; when hardly any has it, the field has another name (it is not a law without a ministry)."""
    assert any("name a ministry" in f for f in broken(graph, lambda g: [n.pop("ministries", None) for n in g["nodes"]]))


def broken(graph, how):
    bad = copy.deepcopy(graph)
    how(bad)
    return check_graph.check(bad)[0]


def test_each_fault_is_found_and_named(graph):
    section = next(n for n in graph["nodes"] if n["type"] == "section")
    assert any("stand twice" in f for f in broken(graph, lambda g: g["nodes"].append(dict(section))))
    assert any("not there" in f for f in broken(graph, lambda g: g["edges"].append({"id": "edge:HENVISER_TIL:a:b:999", "type": "HENVISER_TIL", "from": section["id"], "to": "section:gone:x"})))
    assert any("no document or under no heading" in f for f in broken(graph, lambda g: next(n for n in g["nodes"] if n["id"] == section["id"]).update(chapter_id="chapter:gone:1")))
    assert any("left out" in f for f in broken(graph, lambda g: g["meta"].update(files_left_out=[{"file": "nl/x.xml", "pack": "laws", "reason": "no sections"}])))
    assert any("words in the file that are not in their text" in f for f in broken(graph, lambda g: g["meta"].update(sections_with_words_left_out=[section["id"]])))
    assert any("does not say whether" in f for f in broken(graph, lambda g: g["meta"].pop("sections_with_words_left_out")))
    assert any("words outside their sections that are not in the text" in f for f in broken(graph, lambda g: g["meta"].update(documents_with_outside_text_left_out=["law:2001-01-01-1"])))
    assert any("text outside the sections was compared" in f for f in broken(graph, lambda g: g["meta"].pop("documents_with_outside_text_left_out")))
    assert any("pictures that no section and no text tells of" in f for f in broken(graph, lambda g: g["meta"].update(documents_with_pictures_not_told_of=["law:2001-01-01-1"])))
    assert any("whether every picture was counted" in f for f in broken(graph, lambda g: g["meta"].pop("documents_with_pictures_not_told_of")))
    listed = {"id": "outside_text:law:2001-01-01-1:vedlegg-1", "type": "outside_text", "law_id": "law:2001-01-01-1", "ordinal": 1, "after_sections": 2, "text": "N.N. | Date of birth: 1 January 1900"}
    assert broken(graph, lambda g: g["nodes"].append(listed)) == [f"1 texts outside the sections are about private persons and are not held back; first: ['{listed['id']}']"]
    assert broken(graph, lambda g: g["nodes"].append({**listed, "text": None, "withheld": "private_persons"})) == []
    masked = {**listed, "text": "Anlegg 1 | [navn utelatt] | Oslo", "names_left_out": 1}   # issue #546
    assert broken(graph, lambda g: g["nodes"].append(masked)) == []
    assert broken(graph, lambda g: g["nodes"].append({**masked, "names_left_out": 2})) == [f"1 texts outside the sections have a name taken out and do not say where; first: ['{listed['id']}']"]

    def twice(g):
        first = max((n for n in g["nodes"] if n["type"] == "paragraph" and n["section_id"] == section["id"]), key=lambda n: n["ordinal"])
        for step, (kind, text) in enumerate((("punkt:1.", "Tjenester, herunder:legevakt, oghelsestasjon"), ("punkt:a.", "legevakt, og"), ("punkt:b.", "helsestasjon")), start=1):
            ordinal = first["ordinal"] + step
            g["nodes"].append({**first, "id": f"paragraph:{section['id']}:{ordinal}", "ordinal": ordinal, "kind": kind, "text": text})

    assert broken(graph, twice) == [f"1 sections have a paragraph that repeats the list points after it; first: ['{section['id']}']"]
    assert any("schema check" in f for f in broken(graph, lambda g: next(n for n in g["nodes"] if n["type"] == "law").pop("title")))


def test_a_graph_far_too_small_is_not_the_packs_whole(graph, monkeypatch):
    monkeypatch.setattr(check_graph, "FEWEST_DOCUMENTS", 4000)
    assert any("is not Lovdata's two packs whole" in f for f in check_graph.check(graph)[0])


def test_the_build_script_runs_the_check_before_the_build():
    script = (ROOT / "scripts" / "netlify_build.sh").read_text("utf-8")
    assert script.index("scripts/check_graph.py") < script.index("-m ogl_publish build")


# --- content checks named by QA, and the comparison with the live build ---------------------------------------

def test_a_named_law_that_is_gone_or_halved_and_a_section_without_text_are_found(graph, monkeypatch):
    law = next(n["id"] for n in graph["nodes"] if n["type"] == "law")
    monkeypatch.setattr(check_graph, "NAMED_LAWS", {law: ("prøveloven", 2), "law:1900-01-01-1": ("en lov som ikke finnes", 1)})
    monkeypatch.setattr(check_graph, "MUST_HAVE_TEXT", (law, "1", "prøveloven § 1"))
    failed, seen = check_graph.check(graph)
    assert failed == ["en lov som ikke finnes (law:1900-01-01-1) is not in the graph"] and seen["share_of_sections_with_text"] == 1.0
    monkeypatch.setattr(check_graph, "NAMED_LAWS", {law: ("prøveloven", 3)})
    assert any("fewer than 3 is less than half" in f for f in check_graph.check(graph)[0])
    monkeypatch.setattr(check_graph, "NAMED_LAWS", {})
    monkeypatch.setattr(check_graph, "MUST_HAVE_TEXT", (law, "99", "prøveloven § 99"))
    assert check_graph.check(graph)[0] == ["prøveloven § 99 is not there with text"]


def with_a_second_law(graph: dict, sections: int) -> tuple[dict, str]:
    """The graph with one more law beside the first: ``sections`` sections, each with text, numbered from 1."""
    two = copy.deepcopy(graph)
    first = next(n for n in two["nodes"] if n["type"] == "law")
    other = "law:1900-01-01-1"
    two["nodes"].append(dict(first, id=other))
    one_section = next(n for n in two["nodes"] if n["type"] == "section" and n["law_id"] == first["id"])
    one_paragraph = next(n for n in two["nodes"] if n["type"] == "paragraph" and n.get("text"))
    for number in range(1, sections + 1):
        section_id = f"section:1900-01-01-1:paragraf-{number}"
        two["nodes"].append(dict(one_section, id=section_id, law_id=other, number=str(number)))
        two["nodes"].append(dict(one_paragraph, id=f"paragraph:1900-01-01-1:{number}", section_id=section_id))
    return two, other


def test_of_two_acts_for_one_named_law_each_that_is_in_the_pack_must_pass(graph, monkeypatch):
    """QA on PR 137: both forvaltningslover stand in the pack. One of them emptied must fail, though the other is whole."""
    law = next(n["id"] for n in graph["nodes"] if n["type"] == "law")
    both, other = with_a_second_law(graph, 2)
    monkeypatch.setattr(check_graph, "NAMED_LAWS", {law: ("prøveloven", 2)})
    monkeypatch.setattr(check_graph, "MUST_HAVE_TEXT", (law, "1", "prøveloven § 1"))
    monkeypatch.setattr(check_graph, "ALSO_KNOWN_AS", {law: {other: 2}})
    for name in ("FEWEST_DOCUMENTS", "FEWEST_SECTIONS", "LEAST_SHARE_LANDING"):
        monkeypatch.setattr(check_graph, name, 0)
    assert [f for f in check_graph.check(both)[0] if "prøveloven" in f] == []

    def without_sections_of(g: dict, gone: str) -> dict:
        out = copy.deepcopy(g)
        keep = {n["id"] for n in out["nodes"] if n["type"] == "section" and n["law_id"] != gone}
        out["nodes"] = [n for n in out["nodes"] if not (n["type"] == "section" and n["id"] not in keep)
                        and not (n["type"] == "paragraph" and n.get("section_id") not in keep)]
        return out

    for emptied in (law, other):   # the named law emptied, then the act that took its place emptied
        found = [f for f in check_graph.check(without_sections_of(both, emptied))[0] if "prøveloven" in f]
        assert found == [f"prøveloven ({emptied}) has 0 sections; fewer than 2 is less than half of what it had", f"prøveloven § 1 is not there with text ({emptied})"]

    def without_law(g: dict, gone: str) -> dict:
        out = without_sections_of(g, gone)
        out["nodes"] = [n for n in out["nodes"] if n["id"] != gone]
        return out

    for gone in (law, other):      # one of them out of the pack altogether: the checks hold for the one that is there
        assert [f for f in check_graph.check(without_law(both, gone))[0] if "prøveloven" in f] == []
    neither = [f for f in check_graph.check(without_law(without_law(both, law), other))[0] if "prøveloven" in f]
    assert neither == [f"prøveloven ({law} or {other}) is not in the graph", f"prøveloven § 1 is not there with text ({law})"]


def test_both_forvaltningslover_are_named_with_their_own_floor():
    assert check_graph.ALSO_KNOWN_AS == {"law:1967-02-10-0": {"law:2025-06-20-81": 50}}
    assert check_graph.NAMED_LAWS["law:1967-02-10-0"] == ("forvaltningsloven", 35) and check_graph.MUST_HAVE_TEXT[:2] == ("law:1967-02-10-0", "28")


def test_too_few_sections_with_text_and_too_few_references_landing_are_found(graph, monkeypatch):
    law = next(n["id"] for n in graph["nodes"] if n["type"] == "law")
    monkeypatch.setattr(check_graph, "NAMED_LAWS", {})
    monkeypatch.setattr(check_graph, "MUST_HAVE_TEXT", (law, "1", "prøveloven § 1"))
    bare = copy.deepcopy(graph)
    for node in bare["nodes"]:
        if node["type"] == "paragraph" and not node["section_id"].endswith("paragraf-1"):
            node["text"] = ""
    assert any("of sections have text" in f for f in check_graph.check(bare)[0])
    monkeypatch.setattr(check_graph, "LEAST_SHARE_LANDING", 0.99)
    assert any("of references land on a node" in f for f in check_graph.check(graph)[0])


against_live = load("check_against_live", ROOT / "scripts" / "check_against_live.py")


@pytest.fixture
def served(tmp_path):
    from ogl_publish.export import export
    from ogl_publish.store import load as load_build
    from test_publish import make_build

    database = load_build(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    return database, tmp_path / "dist" / "data"


def test_a_build_equal_to_the_live_one_passes_and_one_that_lost_sections_does_not(served, tmp_path):
    import json

    database, live = served
    failed, seen = against_live.compare(database, live)
    assert failed == [] and seen["compared"] and seen["section_ids_gone"] == 0 and seen["live_section_ids"] == 3
    more = tmp_path / "more"
    more.mkdir()
    build = json.loads((live / "build.json").read_text("utf-8"))
    for table in build["tables"]:
        if table["table"] == "section":
            table["rows"] = 4
    (more / "build.json").write_text(json.dumps(build), "utf-8")
    (more / "section_ids.txt").write_text((live / "section_ids.txt").read_text("utf-8") + "section:2001-01-01-1:paragraf-9\n", "utf-8")
    failed, seen = against_live.compare(database, more)
    assert len(failed) == 2 and "section: 4 in the live build and 3 in the new one" in failed[0] and "1 of the live build's 4 section ids are gone" in failed[1]
    assert seen["first_gone"] == ["section:2001-01-01-1:paragraf-9"]


def test_with_nothing_to_compare_with_it_says_so_and_goes_on(served, tmp_path, monkeypatch, capsys):
    database, live = served
    empty = tmp_path / "empty"
    empty.mkdir()
    assert against_live.compare(database, empty) == ([], {"compared": False, "why": "no live build was fetched"})
    (empty / "build.json").write_text("<html>not found</html>", "utf-8")
    assert against_live.compare(database, empty)[1]["compared"] is False
    only_counts = tmp_path / "counts"
    only_counts.mkdir()
    (only_counts / "build.json").write_text((live / "build.json").read_text("utf-8"), "utf-8")
    failed, seen = against_live.compare(database, only_counts)
    assert failed == [] and "no list of section ids" in seen["section_ids"]


def test_a_large_change_is_let_through_only_when_someone_says_so(served, tmp_path, monkeypatch, capsys):
    import json

    database, live = served
    more = tmp_path / "more"
    more.mkdir()
    build = json.loads((live / "build.json").read_text("utf-8"))
    for table in build["tables"]:
        table["rows"] = table["rows"] * 2
    (more / "build.json").write_text(json.dumps(build), "utf-8")
    assert against_live.main([str(database), str(more)]) == 1
    monkeypatch.setenv("OGL_ACCEPT_LARGE_CHANGE", "1")
    assert against_live.main([str(database), str(more)]) == 0 and '"accepted_by_OGL_ACCEPT_LARGE_CHANGE": true' in capsys.readouterr().out


def test_with_a_live_address_a_build_that_could_not_be_compared_is_stopped(served, tmp_path, monkeypatch, capsys):
    """On production the comparison is the strongest check; a fetch that failed must not pass with only a log line."""
    database, live = served
    empty = tmp_path / "empty"
    empty.mkdir()
    assert against_live.main([str(database), str(empty)]) == 0            # a desk: no address, nothing to compare with
    assert against_live.main([str(database), str(empty), ""]) == 0        # the script's empty address is the same
    assert against_live.main([str(database), str(empty), "https://example.invalid"]) == 1
    assert "could not be compared with the one that is live at https://example.invalid: no live build was fetched" in capsys.readouterr().out
    (empty / "build.json").write_text("<html>not found</html>", "utf-8")
    assert against_live.main([str(database), str(empty), "https://example.invalid"]) == 1
    monkeypatch.setenv("OGL_ACCEPT_LARGE_CHANGE", "1")                    # that switch is for a large change, not for this
    assert against_live.main([str(database), str(empty), "https://example.invalid"]) == 1
    monkeypatch.delenv("OGL_ACCEPT_LARGE_CHANGE")
    monkeypatch.setenv("OGL_FIRST_BUILD", "1")
    capsys.readouterr()
    assert against_live.main([str(database), str(empty), "https://example.invalid"]) == 0
    assert '"let_through_by_OGL_FIRST_BUILD": true' in capsys.readouterr().out
    assert against_live.main([str(database), str(live), "https://example.invalid"]) == 0   # compared: the switch changes nothing


def test_the_first_build_switch_does_not_let_a_large_change_through(served, tmp_path, monkeypatch):
    import json

    database, live = served
    more = tmp_path / "more"
    more.mkdir()
    build = json.loads((live / "build.json").read_text("utf-8"))
    for table in build["tables"]:
        table["rows"] = table["rows"] * 2
    (more / "build.json").write_text(json.dumps(build), "utf-8")
    monkeypatch.setenv("OGL_FIRST_BUILD", "1")
    assert against_live.main([str(database), str(more), "https://example.invalid"]) == 1


def packs_with(folder, laws=(), regulations=()):
    """Two packs as Lovdata names them, with an empty file for each document."""
    import io
    import tarfile

    folder.mkdir()
    for name, letters, keys in (("gjeldende-lover.tar.bz2", "nl", laws), ("gjeldende-sentrale-forskrifter.tar.bz2", "sf", regulations)):
        with tarfile.open(folder / name, "w:bz2") as archive:
            for key in keys:
                year, month, day, number = key.split("-")
                archive.addfile(tarfile.TarInfo(f"{letters}/{letters}-{year}{month}{day}-{int(number):03d}.xml"), io.BytesIO(b""))
    return folder


def with_more_live(live, folder, ids):
    """A live build that had these section ids too."""
    folder.mkdir()
    (folder / "build.json").write_text((live / "build.json").read_text("utf-8"), "utf-8")
    (folder / "section_ids.txt").write_text((live / "section_ids.txt").read_text("utf-8") + "".join(i + "\n" for i in ids), "utf-8")
    return folder


def test_a_document_the_source_dropped_is_told_from_one_our_reader_lost(served, tmp_path):
    # Issue #1590. Two documents of the live build are gone: the newest packs still have one of them (a regulation), and not the other.
    database, live = served
    more = with_more_live(live, tmp_path / "more", ["section:1999-03-03-3:paragraf-1", "section:1999-03-03-3:paragraf-2", "section:1998-04-04-40:paragraf-1"])
    packs = packs_with(tmp_path / "packs", laws=["2001-01-01-1"], regulations=["2002-02-02-2", "1998-04-04-40"])
    failed, seen = against_live.compare(database, more, packs)
    assert "3 of the live build's 6 section ids are gone" in failed[0]
    assert seen["documents_gone"] == 2 and seen["first_documents_gone"] == ["1998-04-04-40", "1999-03-03-3"] and seen["documents_new"] == 0
    assert seen["documents_gone_in_the_packs"] == {
        "not_in_the_packs_so_the_source_dropped_it": 1, "in_the_packs_so_our_reader_lost_it": 1,
        "lost_by_our_reader_by_kind": {"forskrift": 1}, "first_lost_by_our_reader": ["1998-04-04-40"],
        "kind_of_what_the_source_dropped": "not told: a section id does not say whether its document is a law or a regulation"}


def test_without_the_packs_it_says_not_compared_and_names_at_most_twenty_documents(served, tmp_path):
    database, live = served
    gone = [f"section:1990-01-01-{n}:paragraf-1" for n in range(1, 26)]
    more = with_more_live(live, tmp_path / "more", gone)
    _, seen = against_live.compare(database, more)
    assert seen["documents_gone"] == 25 and len(seen["first_documents_gone"]) == 20
    assert seen["documents_gone_in_the_packs"].startswith("not compared: no folder with the packs was given")
    _, seen = against_live.compare(database, more, tmp_path / "no-such-folder")
    assert seen["documents_gone_in_the_packs"].startswith("not compared: the packs in ")
    _, same = against_live.compare(database, live)
    assert same["documents_gone"] == 0 and "documents_gone_in_the_packs" not in same


def test_documents_that_are_new_are_counted_by_kind(served, tmp_path):
    database, live = served
    fewer = tmp_path / "fewer"
    fewer.mkdir()
    (fewer / "build.json").write_text((live / "build.json").read_text("utf-8"), "utf-8")
    (fewer / "section_ids.txt").write_text("".join(i + "\n" for i in (live / "section_ids.txt").read_text("utf-8").split() if ":2002-02-02-2:" not in i), "utf-8")
    _, seen = against_live.compare(database, fewer)
    assert seen["documents_new"] == 1 and seen["documents_new_by_kind"] == {"forskrift": 1} and seen["documents_gone"] == 0


def test_the_packs_change_nothing_about_what_stops_a_build(served, tmp_path, monkeypatch, capsys):
    # The limits are the same with and without the packs: a large change still exits 1, and only the switch lets it through.
    assert (against_live.WITHIN, against_live.MOST_IDS_GONE) == (0.03, 0.02)
    database, live = served
    more = with_more_live(live, tmp_path / "more", ["section:1999-03-03-3:paragraf-1"])
    packs = packs_with(tmp_path / "packs", laws=["2001-01-01-1"], regulations=["2002-02-02-2"])
    assert against_live.main([str(database), str(more)]) == 1
    assert against_live.main([str(database), str(more), "https://example.invalid", "--packs", str(packs)]) == 1
    told = capsys.readouterr().out
    assert '"not_in_the_packs_so_the_source_dropped_it": 1' in told and '"1999-03-03-3"' in told
    assert against_live.main([str(database), str(live), "", "--packs", str(packs)]) == 0
    monkeypatch.setenv("OGL_ACCEPT_LARGE_CHANGE", "1")
    assert against_live.main([str(database), str(more), "https://example.invalid", "--packs", str(packs)]) == 0


def test_the_build_script_gives_the_live_address_to_the_comparison():
    script = (ROOT / "scripts" / "netlify_build.sh").read_text("utf-8")
    assert 'scripts/check_against_live.py "$WORK/served/$build.sqlite" "$WORK/live" "$LIVE" --packs "$PACKS"' in script   # the packs tell what the source dropped from what our reader lost (issue #1590)


def test_the_build_script_compares_with_the_live_build_before_writing_the_folder():
    script = (ROOT / "scripts" / "netlify_build.sh").read_text("utf-8")
    assert script.index("scripts/check_against_live.py") < script.index("-m ogl_publish export")
