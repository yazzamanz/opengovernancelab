"""The citizen's journey in /tvilling/ (issue #1153): a life by age and the quality of life from SSB, in the pack, and the life events of the build in ``liv.json``. No test asks SSB."""

from __future__ import annotations

import itertools
import json
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlsplit

import pytest

from ogl_publish.tvilling import lifeevents, marks
from ogl_publish.tvilling.common import Files, Source, joined
from ogl_publish.tvilling.pack import Pack
from tvilling_pack import __main__ as program
from tvilling_pack import life
from tvilling_pack import web as web_module
from tvilling_pack.web import Patience, SourceError, Web

ONE_YEAR = [f"{age:03d}" for age in range(105)]
GROUPS = ["00-04", "80+"]
# What "*" stands for in each table, when it is not two groups of age.
EVERY = {("14740", "Alder"): life.AGES, ("07902", "AlderX"): [f"{age:03d}" for age in range(107)], ("10325", "Alder"): life.AGES, ("06990", "AlderMorFodsel1"): ["015", "049"], ("08145", "Alder"): ["999A", "019"],
         ("13086", "Alder"): ["18-67", "018"], ("11828", "Alder"): ["18-67", "018"], ("11742", "Alder"): ["18-67", "18-19"], ("14070", "Alder"): ["999", "16-24"], ("13826", "Alder"): ["999", "16-24"],
         ("06071", "HusholdType"): ["001", "000"], ("10914", "Alder"): ["Ialt", "15-19"], ("11628", "Alder"): ["0-991", "0-151", "0-9", "80-151", "160-991"], ("14821", "Alder"): ["Ialt", "18-29"],
         ("06683", "Adopsjonstype"): ["00", "01"], ("14787", "Alder"): ["00", "02"]}
ROW = "<tr><td>{}</td>" + "<td>{}</td><td>1&nbsp;000</td>" * 5 + "</tr>"
ARTICLE = ("<table><tr><th></th>" + "".join(f"<th>{who}</th><th>Antall som svarte</th>" for who in life.ASKED_OF) + "</tr>"
           + "".join(f"<tr><td>{event}:</td>{'<td></td>' * 10}</tr>" + ROW.format("Siste 12 måneder", 7, 16, 11, 4, ":") + ROW.format("Aldri skjedd", 76, 77, 68, 76, 89) for event in [*life.ASKED, "Tvunget seksuell omg."]) + "</table>")


def about(tables: dict[str, list[str]]) -> dict[str, Any]:
    return {"dimension": {name: {"category": {"index": {code: i for i, code in enumerate(codes)}, "label": {code: f"navn {code}" for code in codes}}} for name, codes in tables.items()}, "updated": "2026-06-12T06:00:00Z"}


class Ssb(Web):
    """Answers every question to SSB with 10 for each cell, but for what ``figure`` says of it (table, codes by variable)."""

    def __init__(self, figure: Callable[[str, dict[str, str]], Any] = lambda table, cell: 10, years: dict[str, list[str]] | None = None, article: str = ARTICLE) -> None:
        super().__init__(None)
        self.figure, self.years, self.article, self.asked = figure, years or {}, article, set()

    def bytes(self, address: str, timeout: float = 120.0, headers: dict[str, str] | None = None, patience: Patience | None = None) -> bytes:
        if address == life.ARTICLE_TABLE:
            return self.article.encode()
        path = urlsplit(address).path.split("/")
        table, kind = path[-2], path[-1]
        self.asked.add(table)
        if kind == "metadata":
            return json.dumps(about({"Tid": [str(year) for year in range(2026, 2101)], "HusholdType": ["001", "000"], "Alder": ["00", "02"]})).encode()
        axes = {}
        for name, value in parse_qsl(urlsplit(address).query):
            if not name.startswith("valueCodes["):
                continue
            variable = name[11:-1]
            if variable == "Tid" and not value[0].isdigit():
                axes[variable] = self.years.get(table) or {"top(2)": ["2024", "2025"], "*": ["2022", "2023"] if table in life.GROUPS[4][2] else ["2020", "2021", "2022", "2023"]}[value]
            else:
                axes[variable] = EVERY.get((table, variable), GROUPS) if value == "*" else value.split(",")
        values = [self.figure(table, dict(zip(axes, codes))) for codes in itertools.product(*axes.values())]
        return json.dumps({"class": "dataset", "label": f"{table}: x", "id": list(axes), "size": [len(codes) for codes in axes.values()], "value": values, **about(axes)}).encode()


def test_every_field_says_its_table_and_its_year_and_every_table_is_a_named_source():
    web = Ssb(years={"13702": ["2023", "2024"]})
    made = life.journey(web)
    said = made["life.json"]
    assert set(made) == {"life.json", "folk30.json", "qol.json"} and web.asked == set(life.TABLES)
    assert set(said["src"]) == {*said, *said["n"]} - {"y", "pop", "born", "negy", "n", "src"} - {"dod", "student", "ufor", "ut", "flytt"} | {"live"} and {row[2] for row in said["src"].values()} >= {"2024", "2025"}
    assert said["src"]["foretak"] == ["SSB, tabell 13702", "https://www.ssb.no/statbank/table/13702", "2024"] and said["src"]["bolig"][1:] == ["https://www.ssb.no/statbank/table/06726", "2025"]


def test_the_figures_stand_where_the_page_reads_them():
    said = life.journey(Ssb())["life.json"]
    assert len(said["pop"]) == life.YEARS and {len(year) for year in said["pop"]} == {len(said["dead"])} == {len(said["live"])} == {len(said["left"])} == {106}
    assert said["pop"][0][0] == 20 and said["inn"] == [["00-04", 20, 20], ["80+", 20, 20]] and said["move"] == [["00-04", 20], ["80+", 20]] and said["birth"] == [[15, 10], [49, 10]]
    assert said["uf"] == said["aap"] == [[18, 10]] and said["vold"] == [["0-9", 10], ["80+", 10]] and said["psyk"] == [["18-29", 10]] and said["eier"][1] == ["16-24", 10, 10, 10] and said["syk"][0] == ["navn 00", 10]
    assert said["bor"] == {"00-04": [20, 20], "80+": [20, 20]} and said["born"] == ["navn 001", "navn 000"]
    assert said["n"]["ledig"] == [10_000] * 4 and said["n"]["bolig"] == 10 and said["n"]["adopt"] == 20 and said["n"]["fodt"] == 10 and said["n"]["dod"] == 1060


def test_the_deaths_of_later_years_are_ssbs_own_projection():
    """Issue #1393: the page worked deaths out from the people missing a year later, and said 67 100 in 2056 where SSB's own projection (14742) says 63 468."""
    asked = []
    def figure(table: str, cell: dict[str, str]):
        if table == "14742":
            asked.append(cell)
            return 45546 + (int(cell["Tid"]) - 2026) * 597
        return 10
    said = life.journey(Ssb(figure))["life.json"]
    assert said["dodf"][0] == 45546 and said["dodf"][30] == 45546 + 30 * 597 and len(said["dodf"]) == life.YEARS
    assert {(c["InnvandrLandbakgr"], c["Framskriv"], c["ContentsCode"]) for c in asked} == {("00", "MMM", "Dode")} and [c["Tid"] for c in asked][:2] == ["2026", "2027"]
    assert said["src"]["dodf"][:2] == ["SSB, tabell 14742: framskrevne dødsfall, hovedalternativet", "https://www.ssb.no/statbank/table/14742"]
    with pytest.raises(SourceError, match="14742"):
        life.journey(Ssb(lambda table, cell: None if table == "14742" and cell["Tid"] == "2050" else 10))


def test_a_year_ssb_has_only_opened_is_not_the_newest():
    """SSB puts a new year in a table before the figures are there."""
    def figure(table: str, cell: dict[str, str]) -> Any:
        return (None if cell["Alder"] != "000" else 99) if table == "10325" and cell["Tid"] == "2025" else 10
    said = life.journey(Ssb(figure))["life.json"]
    assert said["src"]["dead"][2] == "2024" and set(said["dead"]) == {10} and said["src"]["birth"][2] == "2025"


@pytest.mark.parametrize(("table", "of"), [("10325", {"Alder": "050"}), ("06990", {"AlderMorFodsel1": "049"}), ("09203", {"Alder": "80+"}), ("14740", {"Alder": "105+"}), ("06726", {}), ("06683", {"Adopsjonstype": "01"}),
                                              ("13586", {}), ("07902", {"AlderX": "100"}), ("08145", {"Alder": "999A"})])
def test_a_figure_that_is_not_there_is_never_a_nought_in_a_sum(table: str, of: dict[str, str]):
    with pytest.raises(SourceError):
        life.journey(Ssb(lambda t, cell: None if t == table and of.items() <= cell.items() else 10))


def test_a_group_ssb_says_nothing_of_is_left_out_of_its_list():
    said = life.journey(Ssb(lambda t, cell: None if t == "11628" and cell["Alder"] == "80-151" else 10))["life.json"]
    assert said["vold"] == [["0-9", 10]]


def test_what_people_say_happened_is_read_from_ssbs_own_table():
    said = life.happened(Ssb())
    assert set(said) == {"ledig", "brudd", "gjeld", "syk", "narmest", "dod", "syktbarn", "parorende", "vold"} and said["vold"] == [7, 16, 11, 4, None]


@pytest.mark.parametrize("article", ["<html>Siden finnes ikke</html>", ARTICLE.replace("25-44 år", "25-39 år"), ARTICLE.replace("Samlivsbrudd", "Skilsmisse"), ARTICLE.replace("Siste 12 måneder", "Siste år")])
def test_another_table_in_the_article_is_not_read_as_this_one(article: str):
    with pytest.raises(SourceError, match="not the one it was"):
        life.happened(Ssb(article=article))


def test_the_quality_of_life_has_a_gap_where_ssb_did_not_ask():
    """The groups by household begin in 2022. A later line must not slide back to 2020."""
    said = life.quality(Ssb(lambda table, cell: {"AntallSvar": 576, "Gjsn": 6.9}.get(cell["ContentsCode"], 24.3)))
    assert said["years"] == ["2020", "2021", "2022", "2023"] and said["l"]["liv"]["ale"] == [None, None, 24.3, 24.3] and said["m"]["men"]["a80+"] == [6.9] * 4 and said["n"]["a80+"] == 576
    assert set(said["l"]) == {*life.SIDES.values(), *life.MEANING.values(), "ens"} and "ens" not in said["m"] and {len(groups) for groups in said["l"].values()} == {17} == {len(said["n"])}


def test_a_last_year_without_an_answer_is_not_shown():
    with pytest.raises(SourceError, match="no figure for the last year"):
        life.quality(Ssb(lambda table, cell: None if cell["Tid"] == "2023" else 10))


def test_the_pack_marks_the_tie_ai_made_and_the_ages_are_joined_as_the_build_has_them(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    web = Ssb()
    assert program.make(tmp_path / "a", None, web, date(2026, 12, 29), ["life"]) == 0
    pack, files = Pack(tmp_path / "a" / "unpacked"), Files(tmp_path / "t")
    assert pack.names == ["folk30.json", "life.json", "qol.json"] and [(m["file"], m["part"], m["review_status"]) for m in pack.ai] == [("life.json", "neg", "unreviewed")]
    assert {source["publisher"] for source in pack.sources} == {"SSB"} and len(pack.sources) == len(life.TABLES) + 1
    pack.copy(files, Source(tmp_path), [0, 6, 67])
    people = json.loads((tmp_path / "t" / "folk30.json").read_text("utf-8"))
    assert people["cuts"] == [0, 6, 67] and people["m"][0] == people["k"][34] == [60, 610, 390] and people["lo"][0] == 2120 and people["y"] == 2026
    pack.copy(files, Source(tmp_path))
    assert json.loads((tmp_path / "t" / "folk30.json").read_text("utf-8"))["cuts"] == list(range(106))


def test_the_ages_are_joined_without_losing_anybody():
    assert joined([1, 2, 3, 4], [0, 1, 3]) == [1, 5, 4]


def test_ssb_is_never_asked_more_than_thirty_questions_a_minute(monkeypatch: pytest.MonkeyPatch):
    """QA on PR 1291: the job asked about 80 a minute. The clock is a false one, and every answer comes at once."""
    now, asked, answers = [0.0], [], Ssb()

    def once(address: str, *_: Any) -> bytes:
        asked.append((urlsplit(address).netloc, now[0]))
        return answers.bytes(address)
    monkeypatch.setattr(web_module.time, "sleep", lambda seconds: now.__setitem__(0, now[0] + seconds))
    monkeypatch.setattr(web_module.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(web_module, "SSB", web_module.Pacer(web_module.SSB_PAUSE))
    monkeypatch.setattr(web_module, "_once", once)
    life.journey(Web())
    times = [at for host, at in asked if host in web_module.SSB_HOSTS]
    assert len(times) >= len(life.TABLES) and max(sum(start <= at < start + 60 for at in times) for start in times) <= 30


# --- the life events of the build

MARK = {"generated_by": {"model": "A", "version": "1"}, "written_on": "2026-12-29", "review_status": "unreviewed"}
EVENT = {**MARK, "id": "life_event:prove", "label": "Noe skjer", "short_label": "Skjer", "typical_age": 40.0, "needs": ["Ro", "Tid", "Hjelp"], "question": "Kan det bli enklere?",
         "priority_list": {"publisher": "Digdir", "url": "https://www.digdir.no/x"}, "links": {"section": [{"id": "section:1", "through": [], "by_section": []}]},
         "count": {**MARK, "count_id": "x", "count": 1200, "words": "mennesker", "contents_label": "Personer", "parts": 2, "ssb_table": "00000", "year": "2025", "source_url": "https://data.ssb.no/x", "table_updated": None},
         "services": [{**MARK, "id": "s1", "service_type_id": "service_type:hjelp", "label": "Hjelp", "asks": "application", "instead_of_group": "1", "information": ["health"], "usual": True}],
         "proposals": [{**MARK, "id": "p1", "label": "Én melding", "what": "Meldingen går videre.", "questions": [{"question_nb": "Vil du?", "answers": [{"answer_nb": "Ja", "service_types": ["service_type:hjelp"]}, {"answer_nb": "Nei", "service_types": []}]}],
                        "prototypes": [{"title_nb": "Én melding", "stage": "outline"}]}]}


def events(tmp_path: Path, rows: list[dict[str, Any]]) -> Source:
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "life_events.json").write_text(json.dumps(rows), "utf-8")
    return Source(tmp_path)


def test_a_life_event_has_its_services_its_count_and_its_proposal_and_om_json_says_ai_wrote_them(tmp_path: Path):
    source = events(tmp_path, [EVENT, {**EVENT, "id": "life_event:uten", "count": None, "priority_list": None, "proposals": []}])
    lifeevents.write(Files(tmp_path / "t"), source)
    first, other = json.loads((tmp_path / "t" / "liv.json").read_text("utf-8"))["e"]
    assert first == {"id": "prove", "w": "Noe skjer", "k": "Skjer", "a": 40.0, "b": ["Ro", "Tid", "Hjelp"], "q": "Kan det bli enklere?", "d": ["Digdir", "https://www.digdir.no/x"],
                     "n": [1200, "mennesker", "2025", "SSB, tabell 00000", "https://data.ssb.no/x", 2], "s": [["hjelp", "application", "1", ["health"], True]],
                     "p": [{"w": "Én melding", "t": "Meldingen går videre.", "q": [["Vil du?", [["Ja", ["hjelp"]], ["Nei", []]]]], "x": [["Én melding", "outline"]]}]}
    assert other["n"] is None and other["d"] is None and other["p"] == []  # no figure is no figure, never nought
    said = marks.of(source)
    assert {row["part"] for row in said if row["file"] == "liv.json"} == {"e", "e.n", "e.p", "e.s"} and marks.faults(tmp_path / "data", {"ai": said, "read": sorted(source.seen)}) == []


def test_a_build_without_life_events_has_no_file(tmp_path: Path):
    lifeevents.write(Files(tmp_path / "t"), Source(tmp_path))
    assert not list((tmp_path / "t").iterdir())
