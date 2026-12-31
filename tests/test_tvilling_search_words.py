"""The table search of /tvilling/ finds a service by its everyday word and a law by its number, title, abbreviation or nynorsk name (issue #1302).

The words are the ones the testers tried on the live site on 29 December 2026. The search is run in Node on the page's own code, with the portal's word lists
(site/portal/src/words.js). The rows are as data.json and data/documents.json of the build of 30 December 2026 hold them.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from node_script import run_node

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "tvilling" / "src"
WORDS = (ROOT / "site" / "portal" / "src" / "words.js").read_text("utf-8")

# data.json services: [name, area, level, legal basis, id, result, for whom]; the basis is left out, the search does not read it
SERVICES = [
    ["Åpen barnehage", "Barnehage", "kommune", [], "aapen-barnehage", "Et sted der barn og voksne kan leke og møte andre uten å ha fast barnehageplass.",
     "Barn under skolealder sammen med foreldre eller andre voksne"],
    ["Plass i barnehage", "Barnehage", "kommune", [], "barnehageplass", "", "Barn fra ett år til skolestart"],
    ["Grunnskoleopplæring", "Skole og SFO", "kommune", [], "grunnskoleopplaering", "", "Barn og unge fra det året de fyller seks til de har fullført 10. trinn"],
    ["Dispensasjon fra krav til bemanning i barnehage", "Barnehage", "kommune", [], "dispensasjon-fra-bemanningskrav-i-barnehage", "", "Barnehageeiere"],
    ["Behandling av byggesøknader", "Plan, bygg og eiendom", "kommune", [], "byggesaksbehandling", "",
     "Den som søker om tillatelse til et tiltak etter plan- og bygningsloven, for eksempel å bygge, rive, endre bruk eller dele en eiendom"],
    ["Helsetjenester i hjemmet og praktisk bistand", "Helse og omsorg", "kommune", [], "helse-og-omsorgstjenester-i-hjemmet", "",
     "Personer som trenger helsehjelp eller hjelp i dagliglivet der de bor"],
    ["Plass i sykehjem eller bolig tilrettelagt for heldøgns tjenester", "Helse og omsorg", "kommune", [], "plass-i-sykehjem", "",
     "Personer som ikke kan få nødvendig hjelp der de bor"],
    ["Dagpenger", "Arbeid og penger", "stat", [], "stat-dagpenger", "Du får penger til å leve av når du er arbeidsledig eller permittert.", "Arbeidsledige og permitterte"],
    ["Kontantstøtte", "Barn og familie", "stat", [], "stat-kontantstoette", "Du får støtte når et lite barn ikke har fulltidsplass i barnehage.",
     "Foreldre med barn uten full barnehageplass"],
    ["Innsyn i byggesaksarkiv", "Plan, bygg og eiendom", "kommune", [], "innsyn-i-byggesaksarkiv",
     "Du får se eller bestille tegninger, ferdigattester og andre dokumenter fra byggesaker.", "Boligeiere, naboer, meglere og andre som trenger dokumenter fra byggesaker"],
]
# data.json docs: [name, kind (0 law, 1 regulation), ministry, day changed, number]
DOCS = [["Barnehageloven", 0, 11, 4737, "2005-06-17-64"], ["Plan- og bygningsloven", 0, 9, 4564, "2008-06-27-71"],
        ["Byggesaksforskriften (SAK 10)", 1, 9, 4566, "2010-03-26-488"]]
# data/documents.json: [id, kind, number, title, short title, ...]
DOCUMENTS = [["law:2005-06-17-64", "law", "2005-06-17-64", "Lov om barnehager (barnehageloven)", "Barnehageloven – bhl"],
             ["law:2008-06-27-71", "law", "2008-06-27-71", "Lov om planlegging og byggesaksbehandling (plan- og bygningsloven)", "Plan- og bygningsloven – pbl"],
             ["forskrift:2010-03-26-488", "forskrift", "2010-03-26-488", "Forskrift om byggesak (byggesaksforskriften)", "Byggesaksforskriften (SAK 10)"]]


def _between(name: str, start: str, end: str) -> str:
    code = (SRC / name).read_text("utf-8")
    return code[code.index(start): code.index(end, code.index(start))]


def _search(q: str, documents: list[Any] | None = DOCUMENTS, services: list[Any] = SERVICES, docs: list[Any] = DOCS, then: str = "") -> dict[str, Any]:
    if not shutil.which("node"):
        pytest.skip("no node")
    search = _between("tilstand.js", "let bySlug = null;", "let found = []")
    service_rows = _between("flater.js", "const svRows = DATA.services.map((s, k) => ({", "}));").removeprefix("const svRows = ") + "}))"
    program = f"""
const EN = 0, asShown = (x) => x, DATA = {{ docs: {json.dumps(docs)}, services: {json.dumps(services)} }}, D = DATA.docs;
const LEV = ["kommune", "fylkeskommune", "kommune og fylkeskommune", "stat"], LC = {{}}, P = "", hits = DATA.docs.map(() => []);
const S = {{ q: {json.dumps(q)} }}, narrow = () => {{}};
let A = {{ id: "tjenester" }}, U = [];
const askFile = (name) => (name === "../data/documents.json" && {json.dumps(documents)} ? Promise.resolve({json.dumps(documents)}) : Promise.reject(Error(name)));
{WORDS}
{search}
const rows = [...{service_rows}, ...DATA.docs.map((d, i) => ({{ id: "d" + i, i, name: d[0] }}))];
rows.forEach((r) => wordsIn(r)); // the first search asks for the titles
setTimeout(() => {{
  const said = new Set(), has = finder(S.q, said), found = rows.filter(has), rank = ranker(S.q);
  {then}
  console.log(JSON.stringify({{ found: found.map((r) => r.name), said: [...said],
    ranked: [...found].sort((a, b) => rank(a) - rank(b)).map((r) => r.name) }}));
}}, 0);
"""
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


@pytest.mark.parametrize("q, service", [
    ("barnehageplass", "Plass i barnehage"),
    ("sykehjemsplass", "Plass i sykehjem eller bolig tilrettelagt for heldøgns tjenester"),
    ("hjemmehjelp", "Helsetjenester i hjemmet og praktisk bistand"),
    ("hjemmesykepleie", "Helsetjenester i hjemmet og praktisk bistand"),
    ("heimehjelp", "Helsetjenester i hjemmet og praktisk bistand"),
    ("arbeidsløs", "Dagpenger"),
    ("byggesak", "Behandling av byggesøknader"),
    ("sykehjem", "Plass i sykehjem eller bolig tilrettelagt for heldøgns tjenester"),
    ("dagpenger", "Dagpenger"),
])
def test_an_everyday_word_finds_the_service_it_names(q: str, service: str):
    assert service in _search(q)["found"]


@pytest.mark.parametrize("q", ["sykehjemsplass", "hjemmehjelp", "arbeidsløs"])
def test_an_everyday_word_finds_nothing_far_from_it(q: str):
    found = _search(q)["found"]
    assert "Plass i barnehage" not in found and "Barnehageloven" not in found


def test_a_compound_with_plass_needs_the_plass_too():
    found = _search("barnehageplass")["found"]
    assert "Plass i barnehage" in found and "Dispensasjon fra krav til bemanning i barnehage" not in found, "a barnehageplass is not every barnehage"


def test_a_nynorsk_word_is_met_by_whole_words_as_on_the_portal():
    found = _search("skule")["found"]
    assert "Grunnskoleopplæring" in found
    assert "Plass i barnehage" not in found and "Åpen barnehage" not in found, "skole is not skolestart or skolealder"


def test_the_program_s_own_rules_are_no_list_hit():
    assert _search("barnehagelova")["said"] == [] and _search("sykehjemsplass")["said"] == []


def test_the_page_names_the_words_the_list_of_ai_linked_and_no_other():
    assert _search("hjemmehjelp")["said"] == ["hjemmehjelp"]
    # The nynorsk words are the AI list too (ALSO_WRITTEN), so a row they find carries the mark, as on the portal (QA on #1443)
    for q in ("sjukeheim", "sjukeheimen", "skule"):
        got = _search(q)
        assert got["found"] and got["said"] == [q], q
    assert _search("barnehageplass")["said"] == [], "found by its own letters"
    assert _search("sykehjemsplass")["said"] == [], "found by the word sykehjem and the ending plass"


@pytest.mark.parametrize("q, law", [
    ("barnehageloven", "Barnehageloven"),
    ("barnehagelova", "Barnehageloven"),
    ("lov om barnehager", "Barnehageloven"),
    ("2005-06-17-64", "Barnehageloven"),
    ("LOV-2005-06-17-64", "Barnehageloven"),
    ("pbl", "Plan- og bygningsloven"),
    ("bhl", "Barnehageloven"),
    ("byggesaksforskriften", "Byggesaksforskriften (SAK 10)"),
    ("forskrift om byggesak", "Byggesaksforskriften (SAK 10)"),
    ("FOR-2010-03-26-488", "Byggesaksforskriften (SAK 10)"),
])
def test_a_law_is_found_by_its_number_title_abbreviation_and_nynorsk_name(q: str, law: str):
    found = _search(q)["found"]
    assert law in found
    assert not (q == "pbl" and "Barnehageloven" in found)


def test_without_the_titles_a_law_is_still_found_by_its_name_and_number():
    assert "Barnehageloven" in _search("2005-06-17-64", None)["found"]
    assert "Barnehageloven" in _search("barnehagelova", None)["found"]
    assert _search("pbl", None)["found"] == [], "the abbreviation is in the titles only"


def test_both_portals_read_the_same_word_lists():
    portal = (ROOT / "site" / "portal" / "src" / "page.html").read_text("utf-8")
    twin = (SRC / "page.html").read_text("utf-8")
    assert portal.index("<!-- include: words.js -->") < portal.index("<!-- include: find.js -->")
    assert twin.index("<!-- include: portal/words.js -->") < twin.index("<!-- include: tilstand.js -->")
    assert "const SAME_SERVICE" not in (ROOT / "site" / "portal" / "src" / "find.js").read_text("utf-8")
    assert 'review_status: "unreviewed"' in WORDS


def test_an_empty_table_offers_the_portals_search_and_the_list_is_marked_as_ai():
    table = (SRC / "tabell.js").read_text("utf-8")
    assert 'out(P + "search/alt/" + encodeURIComponent(S.q), "Søk etter «" + S.q + "» i hele portalen")' in table
    assert '" til rader som heter noe annet, med en liste over hverdagsord laget av KI i " +' in table
    assert 'new Date(WORD_LISTS.written_on).toLocaleDateString("nb-NO", { month: "long", year: "numeric" }) +' in table
    line = table[table.index('" Søket koblet "'):]
    assert line.index('". Ikke validert.",') < line.index("]"), "the line says it is not validated"


# --- what was left of #1302 after #1443: the best match first, the ending -hjelp, and the state's services from the front page ---

# More rows as data.json of the build of 30 December 2026 has them. Støttekontakt stands before Økonomisk stønad, so that the order is the ranking's.
MORE_SERVICES = [
    ["Støttekontakt", "Helse og omsorg", "kommune", [], "stoettekontakt", "", "Personer som trenger hjelp til en meningsfull fritid og sosial kontakt"],
    ["Økonomisk stønad (sosialhjelp)", "Sosiale tjenester og bolig", "kommune", [], "oekonomisk-stoenad", "", "De som ikke kan sørge for sitt livsopphold"],
    ["Hjelp etter seksuelle overgrep", "Helse og omsorg", "kommune", [], "overgrepsmottak",
     "Du får undersøkelse, behandling og støtte av helsepersonell etter et seksuelt overgrep.", "Personer som har vært utsatt for seksuelle overgrep"],
    ["Råd og hjelp mot rotter og skadedyr", "Miljø og helsevern", "kommune", [], "skadedyr",
     "Du får råd om hvordan du forebygger og blir kvitt rotter og andre skadedyr.", "Innbyggere og eiere av bygg"],
]
# A guidance row that names the act, before the act itself
GUIDANCE_FIRST = [["Retningslinjer for innsigelse i plansaker etter plan- og bygningsloven", 2, 9, None,
                   "guidance:Kommunal- og moderniseringsdepartementet:h-2-14"], *DOCS]


@pytest.mark.parametrize("q, first", [
    ("dagpenger", "Dagpenger"),                       # the name itself
    ("sosialhjelp", "Økonomisk stønad (sosialhjelp)"),  # what the name has in brackets
    ("plan- og bygningsloven", "Plan- og bygningsloven"),
    ("pbl", "Plan- og bygningsloven"),                 # the abbreviation
    ("2008-06-27-71", "Plan- og bygningsloven"),       # the number
    ("lov om barnehager", "Barnehageloven"),           # the whole title
    ("barnehageplass", "Plass i barnehage"),           # the service's own id
])
def test_the_best_match_comes_first(q: str, first: str):
    got = _search(q, services=MORE_SERVICES + SERVICES, docs=GUIDANCE_FIRST)
    assert len(got["found"]) > 1 or got["found"] == [first], got
    assert got["ranked"][0] == first, got["ranked"]


def test_a_name_that_holds_the_search_comes_before_a_row_found_by_other_words():
    got = _search("barnehage", services=SERVICES)["ranked"]
    by_name = [n for n in got if "barnehage" in n.lower()]
    assert got[: len(by_name)] == by_name and "Kontantstøtte" in got[len(by_name):], got


def test_the_table_sorts_by_the_ranking_first_and_keeps_the_readers_order_inside_it():
    code = (SRC / "tilstand.js").read_text("utf-8")
    sort = code[code.index("function sorted()"):code.index("function figures()")]
    assert "rank = S.q ? ranker(S.q) : null" in sort
    assert sort.index("near.get(a) - near.get(b)") < sort.index("a.code === me"), "the best match comes before the reader's own kommune"


@pytest.mark.parametrize("q, service", [
    ("overgrepshjelp", "Hjelp etter seksuelle overgrep"),
    ("skadedyrhjelp", "Råd og hjelp mot rotter og skadedyr"),
    ("skadedyrhjelpen", "Råd og hjelp mot rotter og skadedyr"),
])
def test_hjelp_is_split_as_an_ending(q: str, service: str):
    assert service in _search(q, services=MORE_SERVICES + SERVICES)["found"]


def test_hjelp_needs_the_hjelp_too_and_the_portal_keeps_its_endings():
    assert _search("barnehagehjelp", services=MORE_SERVICES + SERVICES)["found"] == [], "a barnehagehjelp is not every barnehage"
    assert "hjelp" not in WORDS[WORDS.index("const ENDING"):WORDS.index("const isWord")], "the portal's search is not widened"


def _elsewhere(q: str, docs: list[Any]) -> int:
    """How many services of Tjenester the front page's search fits that its table has not (``elsewhere``)."""
    tail = "A = { id: 'tvillingen' }; U = [{ id: 'tjenester', rows: rows.filter((r) => r.slug) }];" \
           " console.log(JSON.stringify({ n: elsewhere(has) })); process.exit(0);"
    return _search(q, services=SERVICES, docs=docs, then=tail)["n"]


def test_the_front_page_says_where_the_states_service_is():
    # The front page has the kommuner's services as rows of kind 3 (from /v1/pyramid), not the state's
    here = DOCS + [["Plass i barnehage", 3, 11, None, "service_type:barnehageplass"],
                   ["Plass i sykehjem eller bolig tilrettelagt for heldøgns tjenester", 3, 3, None, "service_type:plass-i-sykehjem"]]
    assert _elsewhere("dagpenger", here) == 1, "Dagpenger is under Tjenester only"
    assert _elsewhere("sykehjemsplass", here) == 0, "the front page has the service itself"
    assert _elsewhere("barnehageplass", here) == 1, "Plass i barnehage is here; Kontantstøtte, the state's, is not"
    assert _elsewhere("barnehageloven", here) == 0


def test_the_line_about_services_elsewhere_opens_tjenester_with_the_search():
    table = (SRC / "tabell.js").read_text("utf-8")
    line = table[table.index("const elsewhereLine"):table.index("/* ---- above the table")]
    assert '" under Tjenester, ikke i denne tabellen. "' in line and "toServices(S.q)" in line
    assert 'location.hash = "tjenester"' in line and line.index("clearAll();") < line.index("S.q = q;"), "no filter there hides them"
    assert "...elsewhereLine()," in table


# krav.js: a demand keeps the number of its law as l, and the documents it rests on as base, as every other row does
DEMANDS = [{"id": "krd0", "kind": 0, "name": "Kontrollere langvarige vedtak", "l": 0, "base": [0], "law": "Barnehageloven", "area3": "Barnevern", "words": "Nemnda skal kontrollere"},
           {"id": "krr0", "kind": 4, "name": "Planbehandling", "l": None, "base": [], "by": "Statistisk sentralbyrå"}]


def _names(q: str, rows: list[Any]) -> list[str]:
    then = f"console.log(JSON.stringify({{ n: {json.dumps(rows)}.filter(finder(S.q)).map((r) => r.name) }})); process.exit(0);"
    return _search(q, then=then)["n"]


@pytest.mark.parametrize("q, found", [("barnevern", ["Kontrollere langvarige vedtak"]), ("bhl", ["Kontrollere langvarige vedtak"]),
                                      ("nemnda", ["Kontrollere langvarige vedtak"]), ("sentralbyrå", ["Planbehandling"]), ("Bergen", [])])
def test_a_demand_from_the_state_is_found_and_the_search_does_not_stop(q: str, found: list[str]):
    # On 31 December 2026 every search on «Statens krav» stopped: the rows said base2, which is services, and held the numbers of documents
    assert _names(q, DEMANDS) == found


def test_the_demands_name_their_law_as_documents_and_not_as_services():
    code = (SRC / "krav.js").read_text("utf-8")
    assert "base2" not in code and "base: x.l == null ? [] : [x.l]" in code


KOMMUNER = [["0301", "Oslo - Oslove", "Oslo", 728714, 0], ["4601", "Bergen", "Vestland", 294860, 0], ["3322", "Nesbyen", "Buskerud", 3200, 0],
            ["3320", "Flesberg", "Buskerud", 2790, 0], ["5501", "Tromsø", "Troms", 79943, 0], ["1121", "Time", "Rogaland", 20000, 0],
            ["1507", "Ålesund", "Møre og Romsdal", 58000, 0], ["1515", "Herøy (Møre og Romsdal)", "Møre og Romsdal", 9000, 0], ["1818", "Herøy (Nordland)", "Nordland", 1900, 0]]


def _places(q: str) -> list[str]:
    then = f"DATA.kom = {{ rows: {json.dumps(KOMMUNER)} }}; console.log(JSON.stringify({{ n: placesIn(S.q).map((p) => p.code || p.fylke) }})); process.exit(0);"
    return _search(q, then=then)["n"]


@pytest.mark.parametrize("q, places", [
    ("Bergen", ["4601"]), ("bergen kommune", ["4601"]), ("4601", ["4601"]), ("berg", ["4601"]), ("barnehage i Bergen", ["4601"]), ("Oslo", ["0301"]),
    ("tromso", ["5501"]), ("aalesund", ["1507"]), ("Herøy", ["1515", "1818"]), ("vestland", ["Vestland"]), ("time", ["1121"]), ("sykehjem i Time", ["1121"]),
    ("en time i uken", []), ("barnehage", []), ("kommune", []), ("os", []), ("", []),
])
def test_a_search_that_names_a_kommune_or_a_fylke_offers_it(q: str, places: list[str]):
    assert _places(q) == places


def test_the_kommune_whose_name_begins_with_the_search_comes_first():
    rows = [{"level": "k", "code": c, "name": n, "fylke": f} for c, n, f, *_ in KOMMUNER]
    then = f"const K = {json.dumps(rows)}.filter(finder(S.q)), rk = ranker(S.q); console.log(JSON.stringify({{ n: K.sort((a, b) => rk(a) - rk(b)).map((r) => r.name) }})); process.exit(0);"
    assert _search("berg", then=then)["n"] == ["Bergen", "Flesberg"]
    assert _search("4601", then=then)["n"] == _search("bergen kommune", then=then)["n"] == ["Bergen"]
    assert _search("tromso", then=then)["n"] == ["Tromsø"]


def test_the_line_with_the_place_stands_first_beside_the_search():
    table = (SRC / "tabell.js").read_text("utf-8")
    assert table.index("...placeLine(),") < table.index("...elsewhereLine(),") and "lockTo(x.code)" in table and "toFylke(x.fylke)" in table
