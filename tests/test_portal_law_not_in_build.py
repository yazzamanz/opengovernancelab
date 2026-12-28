"""A citation to a law the build does not have (issue #405, persona task P-3). The page says that the law is not in the
data and that it cannot say where the provision stands now. It never calls the law repealed and names no successor
(AGENTS.md rule 5): nothing in the data says either."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from test_rundskriv_comments_portal import find, render, text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
BLOCK = '(c => citationBlock(c) || document.createElement("nothing"))'   # the harness prints a node, so "nothing" gets one


def cite(name, numbers=("4-5",), chapters=()):
    """The shape /v1/cite answers with when no document has the name."""
    return {"name": name, "number": numbers[0] if numbers else None, "numbers": list(numbers), "range": [], "chapter_numbers": list(chapters), "chapter_range": [],
            "unread": [], "documents": [], "sections": [], "chapters": []}


def test_a_law_that_is_not_in_the_build_is_said_so_in_plain_words():
    block = render(BLOCK, cite("barnevernloven"))
    said = text(block)
    assert said.startswith("«barnevernloven» er ikke i dataene våre.")
    assert "fra Lovdatas samling av gjeldende regelverk" in said
    assert "som gjelder nå" not in said and "i gjeldende lover" not in said, "the data also holds laws that are passed and not in force (QA on PR 408)"
    assert "siden kan ikke si hvor bestemmelsen står nå" in said
    assert "Treffene under er fra ordsøket" in said


def test_the_page_does_not_call_the_law_repealed_and_names_no_law_in_its_place():
    said = text(render(BLOCK, cite("barnevernloven")))
    assert "Loven kan hete noe annet enn det du skrev, eller den kan være opphevet eller avløst av en ny." in said, "what may be so is said as what may be so, the other name first"
    import re
    assert not re.search(r"\b(er|ble|blei) (opphevet|avløst|erstattet)\b", said), "the page states it as a fact"
    assert "barnevernsloven" not in said and "gjelder ikke lenger" not in said


def test_the_reader_is_given_a_search_among_the_names_and_nothing_is_chosen_for_them():
    links = find(render(BLOCK, cite("barnevernloven")), "a")
    assert [(a["attrs"]["href"], text(a)) for a in links] == [("#search/document/barnevern*", "Søk etter lignende navn blant lovene og forskriftene")]
    assert find(render(BLOCK, cite("lov om barneverntjenester")), "a")[0]["attrs"]["href"] == "#search/document/barneverntjenester*"


@pytest.mark.parametrize("name", ["barnevernloven", "opplæringslova", "lov om barneverntjenester", "byggesaksforskriften", "forskrift om byggesak", "LOV-1992-07-17-100",
                                  "plan- og bygningsloven", "helse- og omsorgstjenesteloven", "fantasi- og tullloven", "lov om sosiale tjenester"])
def test_a_name_that_reads_as_a_laws_or_a_regulations_gets_the_words(name):
    assert "er ikke i dataene våre" in text(render(BLOCK, cite(name)))


@pytest.mark.parametrize("name", ["barnehage", "en setning med", "kommunen skal etter", "", None,
                                  "loven", "forskriften", "etter denne lov", "samme lov", "lova", "i forskrift", "lov om",   # the bare words: QA on PR 408
                                  # words in front of a name, also of a law that is in the data and in force: QA on PR 408, round 2
                                  "i barnevernsloven", "kommunen skal etter barnevernsloven", "etter barnevernloven", "se også barnehageloven", "og barnevernloven",
                                  # a word, "og" and a name are two things; only a hyphen before "og" makes one name: QA on PR 408, round 3
                                  "kommunen og barnevernsloven", "barn og barnevernloven", "plan og bygningsloven"])
def test_words_before_a_sign_that_are_no_laws_name_get_nothing(name):
    """/cite reads whatever stands before § as a name. Only a name that reads as a law's is answered; the rest is a word search."""
    assert render(BLOCK, cite(name))["tag"] == "nothing"


def test_a_regulation_is_called_a_regulation():
    for name in ("byggesaksforskriften", "forskrift om barnehagers"):
        said = text(render(BLOCK, cite(name)))
        assert "Forskriften kan hete noe annet" in said and "Loven kan" not in said, name
    assert "Loven kan hete noe annet" in text(render(BLOCK, cite("opplæringslova")))


def test_an_id_is_answered_as_an_id_with_no_search_for_a_name():
    block = render(BLOCK, cite("lov-1992-07-17-100"))
    said = text(block)
    assert said.startswith("«LOV-1992-07-17-100» er ikke i dataene våre.") and "Ingen lov eller forskrift med denne id-en er i samlingen." in said
    assert "kan hete noe annet" not in said and find(block, "a") == []
    # An id that is not there may be mistyped or a local regulation; the page does not lean towards "repealed" (QA on PR 408).
    assert "Den kan være skrevet feil, være en lokal forskrift, eller være opphevet eller avløst." in said


def test_the_search_among_names_is_never_a_search_for_everything():
    for name in ("barnevernloven", "lov om barneverntjenester", "byggesaksforskriften", "forskrift om byggesak"):
        for a in find(render(BLOCK, cite(name)), "a"):
            assert len(a["attrs"]["href"].split("/")[-1].rstrip("*")) >= 3, (name, a["attrs"]["href"])


def test_a_name_without_a_section_or_a_chapter_gets_nothing_and_a_chapter_alone_is_enough():
    assert render(BLOCK, cite("barnevernloven", numbers=()))["tag"] == "nothing"
    assert "er ikke i dataene våre" in text(render(BLOCK, cite("barnevernloven", numbers=(), chapters=("4",))))


def test_a_law_that_is_in_the_build_is_answered_as_before():
    found = {**cite("matloven", ("7",)), "documents": [{"id": "law:2003-12-19-124", "kind": "law", "title": "Lov om matproduksjon", "short_title": "Matloven", "in_force_state": "in_force", "in_force_next": None}],
             "sections": [{"id": "section:2003-12-19-124:p7", "document_id": "law:2003-12-19-124", "number": "7", "title": "Tittel", "status": "in_force",
                           "document_title": "Lov om matproduksjon", "document_short_title": "Matloven", "document_in_force_state": "in_force", "document_in_force_next": None}]}
    assert "er ikke i dataene våre" not in text(render(BLOCK, found))


# --- a law that is in the data is never said not to be (QA on PR 408, round 4) --------------------------------------
# The title is the one in Lovdata's pack: a second short name in square brackets follows the name in brackets. Read only
# at the very end of the title, the name in brackets was missed, and the search got the words above for a law in force.
NAV_TITLE = "Lov om arbeids- og velferdsforvaltningen (arbeids- og velferdsforvaltningsloven) [Nav-loven]"


def test_the_python_side_reads_the_name_in_brackets_when_square_brackets_follow_it():
    from ogl_ontology.ids.citation import cite_names
    own, read, _ = cite_names("law", "2006-06-16-20", NAV_TITLE, "Nav-loven")
    assert "nav-loven" in own and {"arbeids- og velferdsforvaltningsloven", "lov om arbeids- og velferdsforvaltningen"} <= read
    _, plain, more = cite_names("law", "2005-06-17-64", "Lov om barnehager (barnehageloven)", "Barnehageloven")
    assert "barnehageloven" in plain and not more   # nothing is left out of a title that has no "m.m."


# Issue #1004: a reader leaves "m.m." out, and was told that a law in force may be repealed. Titles as Lovdata's packs write them, and the name without the ending.
AND_MORE = [("Lov om kommunale helse- og omsorgstjenester m.m. (helse- og omsorgstjenesteloven)", "lov om kommunale helse- og omsorgstjenester"),
            ("Lov om arbeidsmiljø, arbeidstid og stillingsvern mv. (arbeidsmiljøloven)", "lov om arbeidsmiljø, arbeidstid og stillingsvern"),
            ("Lov om spesialisthelsetjenesten m.m. (spesialisthelsetjenesteloven)", "lov om spesialisthelsetjenesten"),
            ("Res. om Kongeflaget m.v.", "res. om kongeflaget"), ("Prøvelov om fisk m. m. [prøven]", "prøvelov om fisk"), ("Prøvelov om fisk, m.fl.", "prøvelov om fisk"),
            ("Lov om rom", None),
            # an act about another one: others outside the build have the title without the ending (QA on PR 1038)
            ("Lov om endringer i skatte- og avgiftslovgivningen mv.", None), ("Lov om endringer i markedsføringsloven mv.", None), ("Lov om endringar i opplæringslova m.m.", None), ("Midl. lov om endring i prøveloven m.v.", None),
            ("Delegering av myndighet etter prøveloven m.v.", None), ("Endr. i prøveforskriften m.m.", None), ("Forskrift om opphevelse av prøveforskriften mv.", None)]


@pytest.mark.parametrize(("title", "name"), AND_MORE)
def test_a_title_is_also_found_without_the_words_for_and_more_at_its_end(title, name):
    from ogl_ontology.ids.citation import cite_names, match_cited
    names = cite_names("law", "2011-06-24-30", title, "Prøven")
    assert names[2] == ({name} if name else set())
    assert not name or match_cited(name, [("it", names)]) == ["it"]


def test_a_name_that_is_one_documents_whole_title_never_gives_another_that_adds_and_more():
    from ogl_ontology.ids.citation import cite_names, match_cited
    both = [("whole", cite_names("law", "2009-06-05-32", "Forskrift om skattefrie fondsavsetninger.", None)), ("more", cite_names("law", "2011-12-16-59", "Forskrift om skattefrie fondsavsetninger m.v.", None))]
    assert match_cited("forskrift om skattefrie fondsavsetninger", both) == ["whole"] and match_cited("forskrift om skattefrie fondsavsetninger m.v", both) == ["more"]


def test_an_amending_act_outside_the_build_is_not_told_as_the_one_inside_whose_title_adds_and_more():
    """The acts of 2001 are not in the build. Their titles stay unread, and the page says that they are not in the data (QA on PR 1038)."""
    from ogl_ontology.ids.citation import cite_names, match_cited
    inside = [("2004-12-10-77", "Lov om endringer i skatte- og avgiftslovgivningen mv."), ("more", "Lov om endringer i markedsføringsloven mv.")]
    documents = [(i, cite_names("law", i, title, None)) for i, title in inside]
    assert [match_cited(name, documents) for name in ("lov om endringer i skatte- og avgiftslovgivningen", "lov om endringer i markedsføringsloven")] == [[], []]


def test_the_static_reader_reads_the_same_names_as_the_python_side():
    import json
    from pathlib import Path
    import subprocess
    from ogl_ontology.ids.citation import cite_names
    reader = Path(__file__).resolve().parents[1] / "site" / "portal" / "reader.js"
    cases = [["law", "2006-06-16-20", NAV_TITLE, "Nav-loven"], ["law", "2005-06-17-64", "Lov om barnehager (barnehageloven)", "Barnehageloven"],
             ["forskrift", "2010-03-26-488", "Forskrift om byggesak (byggesaksforskriften)", "Byggesaksforskriften (SAK 10)"],
             *(["law", "2011-06-24-30", title, "Prøven"] for title, _ in AND_MORE)]
    script = ('const vm = require("vm"), fs = require("fs"); const c = vm.createContext({ fetch: () => Promise.reject(new Error("nothing is fetched")), URLSearchParams, console, module: { exports: {} } });'
              'vm.runInContext(fs.readFileSync(process.argv[1], "utf8"), c);'
              'console.log(JSON.stringify(JSON.parse(process.argv[2]).map(a => vm.runInContext("citeNames", c)(...a).map(s => [...s].sort()))));')
    done = subprocess.run([shutil.which("node"), "-e", script, str(reader), json.dumps(cases)], capture_output=True, text=True, check=True)
    for case, answer in zip(cases, json.loads(done.stdout)):
        assert answer == [sorted(names) for names in cite_names(*case)], case
    assert "arbeids- og velferdsforvaltningsloven" in json.loads(done.stdout)[0][1]


def test_the_readers_that_tie_text_to_sections_keep_their_names_as_they_were():
    """Their rules are held to a version (core/ontology/lab/reader_rules.py); the lookup a reader types has its own function."""
    from ogl_ontology.ids.citation import citation_names
    _, read = citation_names("law", "2006-06-16-20", NAV_TITLE, "Nav-loven")
    assert "arbeids- og velferdsforvaltningsloven" not in read
    api = (Path(__file__).resolve().parents[1] / "core" / "publish" / "ogl_publish" / "api.py").read_text("utf-8")
    assert 'documents = [(d, cite_names(d["kind"], d["lov_id"], d["title"], d["short_title"]))' in api
