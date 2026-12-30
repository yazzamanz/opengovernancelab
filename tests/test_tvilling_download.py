"""The file for a reader's own AI (issue #1262): the law stands word for word, every source says what it is, and what is left out is named."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from ogl_publish.tvilling import texts
from ogl_publish.tvilling.texts import Documents

from node_script import NODE, run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
CODE = (SRC / "nedlasting.js").read_text("utf-8")
MODELS = re.search(r"const modelName = .*?\n};", (SRC / "forslag.js").read_text("utf-8"), re.S)[0]
needs_node = pytest.mark.skipif(NODE is None, reason="Node is not here")

LAW, RULE = "law:2000-01-01-1", "forskrift:2001-01-01-2"
FIRST, GONE = "section:2000-01-01-1:paragraf-1", "section:2000-01-01-1:paragraf-2"


def section(number: str, text: str | None, id_: str, status: str = "in_force", **more: Any) -> dict[str, Any]:
    return {"id": id_, "number": number, "title": None, "text": text, "status": status, "pictures": 0, "later_acts": None, "lovdata_url": "https://lovdata.no/x", **more}


def comment(**given: Any) -> dict[str, Any]:
    return {**dict.fromkeys(("comment", "quote", "quote_cut", "document_kind", "publisher_notice", "section_changed_since", "section_url", "quote_url", "page_url", "document_url", "published", "link_class")),
            "issuer": "Direktoratet", "rundskriv_title": "Om loven", "last_changed": "2020-02-03", **given}


def document(id_: str = LAW, **given: Any) -> dict[str, Any]:
    return {"document": {"id": id_, "kind": id_.split(":")[0], "lov_id": id_.split(":")[1], "title": "Lov om noe (noeloven)", "short_title": "Noeloven", "ministries": ["Departementet"], "in_force_state": "in_force"},
            "sections": [section("1", "Første ledd.\nAndre ledd  med to mellomrom.", FIRST), section("2", None, GONE, "repealed")],
            "outside_texts": [], "refers_to": [], "referred_by": [], "section_comments": {}, **given}


def written(call: str, *values: Any) -> Any:
    """What ``call`` gives, with the values as ``v``. ``dn`` and the names of other documents are given here in a simple form."""
    script = f"""const lawN2 = (n) => n, parN = (n) => "§ " + n, dn = (d) => "dag " + d, nf = String, addEventListener = () => {{}};
{MODELS}
{CODE}
const v = {json.dumps(values)}, name = (id) => ({{ "{LAW}": "Noeloven", "{RULE}": "Noeforskriften" }})[id] || null;
console.log(JSON.stringify({call}));"""
    done = run_node(script)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


@needs_node
def test_the_law_stands_word_for_word_and_a_repealed_section_says_so():
    said = written("docText(v[0], null, null, name)", document())
    assert "### § 1\n\nFørste ledd.\nAndre ledd  med to mellomrom." in said["plain"]
    assert "### § 2 (opphevet)" in said["plain"] and "null" not in said["plain"] and "undefined" not in said["plain"]
    assert "https://lovdata.no/lov/2000-01-01-1/§ og nummeret" in said["plain"] and "/les/dokument/law-2000-01-01-1" in said["plain"]


@needs_node
def test_each_thing_an_authority_wrote_says_whether_it_is_all_of_it():
    rows = [comment(comment="Hele teksten.\nTo linjer.", section_url="https://a.no/1"), comment(quote="En del", quote_cut=True, page_url="https://a.no/2", link_class="suggested"),
            comment(page_url="https://a.no/3", last_changed=None, section_changed_since="2021-01-01")]
    said = written("docText(v[0], null, null, name)", document(section_comments={FIRST: rows}))
    whole, part, link = said["full"].split("**Kommentar fra myndighetene: ")[1:]
    assert "Hele kommentaren:\n> Hele teksten.\n> To linjer.\nKilde: https://a.no/1" in whole and "datert dag 2020-02-03" in whole
    assert "Et utdrag. Resten er ikke i dataene våre:\n> En del\nEt program har koblet dette til paragrafen. Ikke validert.\nKilde: https://a.no/2" in part
    assert "uten dato" in link and "Bare lenke. Teksten er ikke i dataene våre." in link and "endret etter at dette ble skrevet" in link
    assert said["notes"] == 3 and "Kommentar fra myndighetene" not in said["plain"]


@needs_node
def test_a_quote_that_is_not_cut_is_still_not_the_whole_document():
    said = written("commentText(v[0])", comment(quote="En setning", quote_cut=False, document_kind="tolkningsuttalelse"))
    assert said.startswith("**Tolkningsuttalelse: Om loven**") and "Et sitat. Hele dokumentet er ikke i dataene våre:\n> En setning" in said and "Hele kommentaren" not in said


@needs_node
def test_a_document_nothing_is_written_about_says_so():
    none = "Vi har ingen rundskriv eller kommentarer til denne i dataene våre."
    bare, noted = (written("docText(v[0], null, null, name)", document(section_comments=c)) for c in ({}, {FIRST: [comment(comment="x")]}))
    assert none in bare["full"] and none not in bare["plain"] and none not in noted["full"]


# Every field of the rows in data/doc and data/legal_sources, and the ones whose words may go into the file. A field with a mark of its own is not copied without it.
COMMENT = {"binding_words", "chapter_heading", "cited_as", "comment", "document_id", "document_kind", "document_url", "heading", "id", "input", "issuer", "last_changed", "link_basis", "page_url", "publisher_notice",
           "publisher_notice_read", "publisher_status", "quote_url", "review_status", "rundskriv", "rundskriv_title", "section_id", "section_url"}
ASKS = {"asks", "difference", "elsewhere", "first_reading", "id", "law_document_id", "law_document_title", "law_quote", "law_section_id", "law_section_number", "law_today_why", "models_read_edition", "models_read_url",
        "quote", "raised_by_ks", "read_from", "read_on", "second_reading", "section_document_id", "section_id", "settled_by", "strength", "under"}


@needs_node
def test_only_these_fields_are_written_and_a_later_reading_has_its_own_mark():
    def copied(said: str) -> set[str]:
        return set(re.findall(r"<(\w+)>", said))
    assert copied(written("commentText(v[0])", {**{k: f"<{k}>" for k in COMMENT}, "link_class": "asserted"})) == {"document_kind", "rundskriv_title", "issuer", "last_changed", "comment", "publisher_notice", "section_url"}
    row = {**{k: f"<{k}>" for k in ASKS}, "circular_id": "r", "stands_in": "law", "law_today": "changed"}
    said = written("[askText(v[0]), askText(v[1])]", row, {**row, "later_reading": {"generated_by": {"model": "Claude", "version": "Opus 5.6"}, "read_on": "<later>", "stands_in": "<later_stands>"}})
    allowed = {"read_on", "quote", "asks", "difference", "law_document_title", "law_section_number", "law_quote", "law_today_why", "read_from"}
    assert copied(said[0]) == allowed and "ny lesning" not in said[0] and copied(said[1]) == allowed | {"later"}
    assert "Det siste er fra en ny lesning av Claude Opus 5.6, en KI, dag <later>. Ikke validert." in said[1]


@needs_node
def test_a_requirement_ai_found_has_both_models_the_day_and_that_no_one_has_checked_it():
    asks = {"circulars": {"r1": {"circular_kind": "Rundskriv", "circular_number": "R-1", "generated_by": {"model": "Claude", "version": "Fable 5.2"}, "checked_by": {"model": "Claude", "version": "Opus 5.6"}}},
            "sections": {FIRST: [{"circular_id": "r1", "read_on": "2026-12-22", "quote": "Kommunen skal", "asks": "Gjøre det.", "stands_in": "circular", "difference": None, "law_quote": None, "law_today": None, "read_from": "https://a.no/r1"}] * 2}}
    said = written("docText(v[0], v[1], null, name)", document(), asks)
    mark = "**Krav KI har funnet i rundskriv R-1** (lest av Claude Fable 5.2, vurdert av Claude Opus 5.6, også en KI, dag 2026-12-22. Ikke validert)"
    assert said["full"].count(mark) == 2 == said["found"], "every one is marked, for an AI may be given only a part of the file"
    assert "KI forstår det slik: Gjøre det." in said["full"] and "KI fant det ikke i loven." in said["full"]


@needs_node
def test_what_stands_outside_the_sections_is_there_and_what_is_held_back_says_so():
    text = {"after_sections": 0, "characters": 9, "withheld": None, "id": "outside_text:a", "title": None, "part": 1, "names_left_out": 1, "pictures": 0, "later_acts": None, "lovdata_url": None}
    held = {**text, "id": "outside_text:b", "after_sections": 2, "withheld": "why", "title": "Vedlegg", "names_left_out": 0}
    said = written("docText(v[0], null, v[1], name)", document(outside_texts=[text, held]), {"outside_text:a": "Delegert.", "outside_text:b": "Skal ikke ut"})["plain"]
    assert said.index("Delegert.") < said.index("### § 1") < said.index("### Vedlegg") and "Skal ikke ut" not in said
    assert "Navn på privatpersoner er tatt ut" in said and "Denne teksten viser vi ikke." in said


@needs_node
def test_the_ties_are_written_where_they_belong():
    to = [["HENVISER_TIL", FIRST, None, "section", "law:1999-01-01-9", "4", None, None, "x"], ["HENVISER_TIL", FIRST, None, "not_placed", None, None, "alkoholloven", None, "x"],
          ["HENVISER_TIL", FIRST, None, "section", "law:1998-01-01-8", "4", None, None, "x", "4"], ["HENVISER_TIL", FIRST, GONE, "section", LAW, "2", None, None, "x"]]
    said = written("docText(v[0], null, null, name)", document(refers_to=to, referred_by=[["HJEMLER", RULE, None, None, FIRST, "x"], ["HENVISER_TIL", RULE, None, None, FIRST, "x"]]))["plain"]
    assert "Viser til: law:1999-01-01-9 § 4." in said and said.count("Noeforskriften") == 1 and "Forskrifter gitt med hjemmel her: Noeforskriften." in said
    assert "1998-01-01-8" not in said, "the program is not sure where that one leads"


@needs_node
def test_the_file_says_what_it_is_and_what_is_not_in_it():
    call = """(() => { const d = docText(v[0], null, null, name), base = { goal: "Finne tidstyver", rows: "# Rader", ties: [["En tjeneste", ["Noeloven"]]], docs: [d], noted: true, why: new Map(), left: [["Bort", "law:3"]], failed: [["Borte", "forskrift:4"]], guides: [["Rundskriv", null]], read: "2026-12-29" };
      return [bundle(base), bundle({ ...base, goal: "", ties: [], docs: [], left: [], failed: [], guides: [] })]; })()"""
    full, table = written(call, document(referred_by=[["HJEMLER", RULE, None, None, FIRST, "x"]]))
    order = ["# Til deg som er KI", "# Rader", "# Reglene radene bygger på", "# Lover og forskrifter", "# Rundskriv og veiledere", "# Dette er ikke med i filen", "Valgt bort av leseren:", "Kunne ikke hentes:", "# Husk"]
    assert [full.index(words) for words in order] == sorted(full.index(words) for words in order) and full.endswith("Slutt på filen.\n")
    for words in ("- Bort: https://forvaltningstvilling.no/les/dokument/law-3", "- Borte: https://forvaltningstvilling.no/les/dokument/forskrift-4", "- Noeforskriften: https://forvaltningstvilling.no/les/dokument/forskrift-2001-01-01-2"):
        assert words in full
    assert "# Reglene radene bygger på\nHvilke regler en tjeneste, et skjema eller en feil hører til, kan være funnet av KI eller et program. Det er ikke validert.\n" in full
    assert "# Rundskriv og veiledere om disse reglene\nHer er bare navn og lenke. Et program eller KI har koblet dem til reglene, og koblingen er ikke validert.\n" in full
    assert full.count("Finne tidstyver") == 2 and "/#" not in full
    assert "ikke med i filen" not in table and "paragraf" not in table and "Bygg bare på radene" in table


@needs_node
def test_the_colour_has_a_word_and_red_can_be_downloaded():
    assert written("[150e3, 151e3, 450e3, 451e3].map((n) => fitOf(n).slice(1, 3))") == [["g", "Liten fil"], ["y", "Middels fil"], ["y", "Middels fil"], ["r", "Stor fil"]]
    assert written("fitOf(1e9)[4]").startswith("Du kan laste den ned likevel.")


@needs_node
def test_a_row_leads_to_the_rules_behind_it_and_to_those_made_under_them():
    data = {"docs": [["Noeloven", 0, 0, None, "2000-01-01-1"], ["Noeforskriften", 1, 0, None, "2001-01-01-2"], ["Skjema", 4, 0, None, "service:brreg:9A"], ["Tjeneste", 3, 0, None, "service_type:t"], ["Rundskriv", 2, 0, None, "g"]],
            "links": [[1, 0], [2, 1], [3, 0], [4, 0]], "wc": [100, 10, 0, 0, 0], "nc": [[0, 5000]]}
    rows = [{"i": 0}, {"doc": 1}, {"i": 3}, {"base": [0, 1, 0]}, {"owner": "x", "links": [None, "https://data.brreg.no/oppgaveregisteret/oppslag/skjema/9A"]}, {"base2": [0]}, {"o": {"i": 0}}, {"links": []}]
    call = """(() => { globalThis.DATA = v[0]; globalThis.surf = () => ({ rows: [{ base: [1] }] });
      return [v[1].map(rulesOf), [...madeUnder(new Set([0]))], roughly([0, 1]), roughly([0, 1], true)]; })()"""
    behind, under, plain, noted = written(call, data, rows)
    assert behind == [[0], [1], [0], [0, 1], [1], [1], [0], []] and under == [[1, 0]] and noted == plain + 5000


def test_what_the_authorities_wrote_is_counted_for_the_colour(tmp_path: Path):
    class Given:
        def read(self, name: str) -> Any:
            assert name == "legal_sources/law-1.json"
            return {"circular_requirements": {"sections": {FIRST: [{"quote": "a" * 10, "asks": "b" * 5, "difference": None, "law_quote": "c"}]}}}
    content = {"section_comments": {FIRST: [comment(comment="x" * 100), comment()]}, "legal_sources": ["circular_requirements"]}
    assert texts._notes(Given(), "law-1", content) == 100 + 2 * 330 + 16 + 390
    assert texts._notes(Given(), "law-1", {"legal_sources": None}) == 0 and Documents().notes == {}


@needs_node
def test_the_closest_linked_rules_can_be_taken_along():
    """Issue #1262: a search for «alkohol» does not find serveringsloven, though a place that serves beer needs a licence under both."""
    to = [["HENVISER_TIL", FIRST, None, "section", "law:3", "4", None, None, "x"], ["HENVISER_TIL", FIRST, None, "section", "law:3", "5", None, None, "x"], ["HJEMLER", None, None, None, "law:4", "1", None, None, "x"],
          ["HENVISER_TIL", FIRST, None, "section", "law:5", "4", None, None, "x", "4"]]
    by = [["HENVISER_TIL", "law:6", None, None, FIRST, "x"], ["HENVISER_TIL", RULE, None, None, FIRST, "x"], ["HJEMLER", "forskrift:7", None, None, FIRST, "x"]]
    docs = [["Noeloven", 0, 0, 0, "2000-01-01-1"], *[[n, 0, 0, 0, str(k)] for k, n in ((3, "Tre"), (4, "Fire"), (5, "Usikker"), (6, "Seks"))], *[["Endringer i noe", 0, 0, 0, "8"]], *[[f"Nr. {k}", 0, 0, 0, str(k)] for k in range(20, 40)]]
    call = """(() => { globalThis.DATA = { docs: v[1] }; globalThis.docOf = (k) => { const i = v[1].findIndex((d) => "l" + d[4] === k); return i < 0 ? null : i; }; globalThis.isAmend = () => false;
      const near = docText(v[0], null, null, name).near; GOT.set(0, { near: [...near, ["law:8", 50]] });
      const first = linkedTo(new Set([0]), (i) => i === 0); GOT.set(0, { near: v[1].slice(6).map((d) => ["law:" + d[4], 1]) });
      return [near, first, linkedTo(new Set([0]), (i) => i === 6).length]; })()"""
    near, first, many = written(call, document(refers_to=to, referred_by=by), docs)
    assert dict(near) == {"law:3": 2, "law:4": 1000, "law:6": 1}, "the program is not sure of the fifth, and what is made under it has a choice of its own"
    assert [i for i, _ in first] == [2, 1, 4] and {i for _, i in first} == {0}, "the act it is made under, then the one it refers to most, and no act that only changes another"
    assert many == 10
    assert "add1 = new Set()," in CODE and "...add1] : [])" in CODE, "none is with until the reader adds it"
    assert "add1.delete(i) || out1.add(i);" in CODE, "taken out again it is not named as left out"


@needs_node
def test_the_ai_is_told_what_a_circular_is_and_that_what_is_missing_is_not_repealed():
    call = """(() => { const d = docText(v[0], null, null, name), base = { goal: "", rows: "# Rader", ties: [], docs: [d], noted: true, why: new Map([[d.id, "koblet til Tre"]]), left: [], failed: [], guides: [], read: null };
      return [bundle(base), bundle({ ...base, docs: [] })]; })()"""
    full, table = written(call, document())
    head = full[: full.index("# Rader")]
    for words in ("Rundskriv og kommentarer er myndighetens syn på loven, ikke loven selv.", "ikke opphevet av den grunn", "Skill mellom fakta, analyse og forslag", "«laget av KI» og «ikke validert»"):
        assert words in head
    assert "Rundskriv" not in table and "Skill mellom fakta" in table and "- Noeloven: koblet til Tre" in full


@needs_node
def test_the_period_in_a_file_is_that_of_the_rows_and_not_of_the_years_in_the_picture():
    """Lovverk opens on a picture that runs from 2026 on, and every file from it said «Periode: 2026 til 2026»."""
    page = (SRC / "pyramide.js").read_text("utf-8")
    line = re.search(r'^    \.\.\.\(A\.notime && !A\.clk \? \[\] : (\[\["Periode", .+\]\])\),$', page, re.M)[1]
    own = re.search(r"const ownP = (.+),\n", (SRC / "flater.js").read_text("utf-8"))[1]
    done = run_node("let A, S; const say = (d) => 'dag ' + d, ownP = " + own + ", at = (a, s) => { A = a; S = s; return " + line + "[0][1]; }, yr = (t) => 'år ' + t;\n"
                    "console.log(JSON.stringify([at({ clk: 'life', yearly: [1], yr }, { from: 1, t: 2, own: { from: 5, t: 9 } }), at({ yearly: [1], yr }, { from: 1, t: 2 }), at({}, { from: 1, t: 2 })]));")
    assert done.returncode == 0, done.stderr[-500:]
    assert json.loads(done.stdout) == ["dag 5 til dag 9", "år 1 til år 2", "dag 1 til dag 2"]
