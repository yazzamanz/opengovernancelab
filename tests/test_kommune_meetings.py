"""Coming political meetings on the kommune's page: who may be asked, what is let through, and what the page says (issue #822). No network."""

from __future__ import annotations

import json
import subprocess
import threading
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from kommune_outlook import meetings
from ogl_publish import api, plainpages
from ogl_publish.build import OPEN_DOCUMENTS, BuildFailed, Input, sha256_of
from ogl_publish.steps import kommunemeetings as step
from ogl_publish.store import load, open_readonly

from test_publish import make_build
from test_rundskriv_comments_portal import NODE, needs_node

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
PAGE = "https://www.prove.kommune.no/politikk/moter/"


@pytest.mark.parametrize("title", [
    "Årsbudsjett 2027 og økonomiplan 2027-2030", "Forskrift om skolekretsgrenser for ungdomstrinnet 2. gangs behandling", "Bosetting av flyktninger 2027",
    "Kommunedelplan for avløp og vannmiljø 2027–2037 – avgrenset høring", "Tilstandsrapport skole", "Gebyr 2027 - sjølvkostområda vatn, avløp, slam, renovasjon og feiing",
])
def test_a_public_matter_is_shown(title):
    assert meetings.shown(title)


@pytest.mark.parametrize("title", [
    "Helse og omsorg - klage fra pårørende", "Omsorgsbolig for Kari Nordmann", "Omsorgsbolig for KARI NORDMANN", "Skole - permisjon for rektor", "Brev om skolen fra Nordmann", "Skoleplass - Kari M. Nordmann",
    "Avløp Prøveveien 12", "Avløp gbnr 12/3", "Avløp 12/3 - ny ledning", "Bolig 12/34/0/0", "Søknad om bolig", "Dispensasjon fra kommuneplan", "Ansettelse av skolesjef", "Valg av medlemmer til barnehageutvalg",
    "Salg av bolig", "Barnevern - rettssak", "Bolig, unntatt offentlighet", "Godkjenning av protokoll om skole", "Æresborger", "Noe ingen kjenner emnet til", "Skole kari@example.no", "Bomavgift på privat veg", "Arealstrategi for Prøve gard",
])
def test_a_title_that_can_point_to_someone_is_left_out(title):
    assert not meetings.shown(title)


def test_a_body_named_after_a_person_is_left_out():
    assert meetings.body_of("Utval for  levekår ") == "Utval for levekår"
    assert [meetings.body_of(t) for t in ("Kari og Ola Nordmanns fond", "Styret for Kari Nordmann", "Møte 1", "Styret for Nordmanns legat")] == [None] * 4


def item(name: str, body: str, day: str, listed: str = "0", status: str = "") -> dict:
    return {"identifier": name, "title": body, "status": status, "properties": {"dato": day, "tid": "09:00", "saksfremlegg": listed}}


def site(robots: str = "User-agent: *\nDisallow: /innsyn", seen: list | None = None):
    """Stands in for one kommune's site, in the shape Acos' module answered on 26 December 2026. The people and matters are made up."""
    lists = {"overviewInit": [item("m-1!a", "Formannskapet", "14.01.2027", "3"), item("m-2!b", "Eldrerådet", "15.01.2027", "2"), item("m-3!c", "Formannskapet", "16.01.2027", status="Møtet er avlyst"), item("m-4!d", "Kari Nordmanns fond", "17.01.2027")],
             "overview": [item("m-5!e", "Planutvalg", "20.12.2026", "9"), item("m-6!f", "Kommunestyret", "17.12.2026", "1"), item("m-7!g", "Kommunestyret", "10.12.2026", "1")]}
    agenda = {"m-1": ["Årsbudsjett 2027", "Klage fra Kari Nordmann om skole", "Eventuelt"], "m-6": ["Tilstandsrapport  skole"]}

    def ask(address: str, body: bytes | None = None) -> str:
        if seen is not None:
            seen.append(address)
        if address.endswith("/robots.txt"):
            return robots
        last = address.rsplit("/", 1)[-1]
        if last in lists:
            return json.dumps({"content": {"searchItems": {"items": lists[last]}}})
        if "/mote/" in address:
            return json.dumps({"content": {"b": [{"key": "MEETING_FILES", "b": [{"title": "Møteinnkalling"}]}, {"key": "MEETING_CASES", "b": [{"title": t} for t in agenda[last[:3]]]}]}})
        return "<html></html>"
    return ask


def test_the_meetings_of_a_kommune_without_what_can_point_to_someone():
    seen: list[str] = []
    rows = meetings.meetings_of("0301", PAGE, date(2026, 12, 26), site(seen=seen))
    assert [(r["kind"], r["body"], r["held_on"], r["matters_listed"], r["matters"]) for r in rows] == [
        ("coming", "Formannskapet", "2027-01-14", 3, ["Årsbudsjett 2027"]), ("coming", "Eldrerådet", "2027-01-15", 2, []), ("held", "Kommunestyret", "2026-12-17", 1, ["Tilstandsrapport skole"])]
    assert rows[0]["url"] == PAGE + "#/details/m-1!a" and rows[0]["starts_at"] == "09:00"
    assert seen[0].endswith("/robots.txt") and not [a for a in seen if "fremmote" in a or "/filer/" in a], "who attended and the documents are never asked for"
    assert sum("/mote/" in a for a in seen) == 2, "an agenda is opened only for the council"


@pytest.mark.parametrize("robots", ["User-agent: *\nDisallow: /", "User-agent: *\nDisallow: /politikk", "User-agent: *\nDisallow: /api"])
def test_a_site_that_says_no_is_asked_for_nothing_more(robots):
    seen: list[str] = []
    with pytest.raises(meetings.SourceError, match="robots"):
        meetings.meetings_of("0301", PAGE, date(2026, 12, 26), site(robots, seen))
    assert [a.rsplit("/", 1)[-1] for a in seen] == ["robots.txt"]


def test_a_redirect_to_another_site_is_not_followed_and_one_on_the_same_site_is(monkeypatch):
    monkeypatch.setattr(meetings, "PAUSE", 0)
    asked: list[tuple[str, str]] = []

    class Site(BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append((self.headers["Host"].split(":")[0], self.path))
            to = {"/moved": "/here", "/away": f"http://localhost:{self.server.server_port}/closed"}.get(self.path)
            self.send_response(302 if to else 200)
            if to:
                self.send_header("Location", to)
            self.end_headers()

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        here = f"http://127.0.0.1:{server.server_port}"
        ask = meetings.visitor(here + "/")
        assert ask(here + "/moved") == ""
        with pytest.raises(meetings.SourceError, match="localhost, which was not asked"):
            ask(here + "/away")
    finally:
        server.shutdown()
        server.server_close()
    assert asked == [("127.0.0.1", "/moved"), ("127.0.0.1", "/here"), ("127.0.0.1", "/away")], "the other site got no question"


def test_one_site_that_is_down_does_not_take_the_others_with_it_and_most_down_stops_the_source():
    def visit(page):
        def down(*_):
            raise OSError("down")
        return down if "voss" in page else site()
    found = meetings.read(date(2026, 12, 26), visit, ("4611", "4618", "4621"))
    assert set(found["missed"]) == {"4621"} and {r["region_code"] for r in found["rows"]} == {"4611", "4618"}
    assert meetings.document(found, "2026-12-26T00:00:00Z")["ok"]
    with pytest.raises(meetings.SourceError, match="could not be read"):
        meetings.read(date(2026, 12, 26), visit, ("4621",))


def test_only_open_addresses_are_on_the_list_of_those_that_are_asked():
    lines = {line["region_code"]: line for line in map(json.loads, meetings.ADDRESSES.read_text("utf-8").splitlines())}
    assert len(set(meetings.READABLE)) == len(meetings.READABLE) and all("stopped_by" not in lines[code] for code in meetings.READABLE)


def test_a_title_that_got_past_the_filter_fails_the_document():
    rows = [{"region_code": "0301", "kind": "coming", "body": "Formannskapet", "held_on": "2027-01-14", "starts_at": None, "url": PAGE, "matters_listed": 1, "matters": ["Klage fra Kari Nordmann"]}]
    assert not meetings.document({"rows": rows, "asked": 1, "answered": ["0301"], "missed": {}}, "2026-12-26T00:00:00Z")["ok"]


def whole(tmp: Path, change=lambda rows: None) -> Path:
    rows = [{**r, "region_code": "0301"} for r in meetings.meetings_of("0301", PAGE, date(2026, 12, 26), site())]
    found = meetings.document({"rows": [*rows, {**rows[0], "region_code": "9998"}], "asked": 2, "answered": ["0301", "9998"], "missed": {}}, "2026-12-26T01:00:00Z")
    change(found["rows"])
    path = tmp / "outlook_meetings.json"
    path.write_text(json.dumps(found), "utf-8")
    return path


def build_with(tmp: Path, path: Path):
    build = make_build(tmp / "make")
    build.inputs.append(Input(name=step.INPUT, path=str(path), source=step.SOURCE, licence=None, licence_verified=False, reuse_basis=OPEN_DOCUMENTS, attribution="Kilde: kommunenes egne møtekalendere"))
    build.input_sha256[step.INPUT] = sha256_of(path)
    step.run(build, {})
    return build


def test_the_kommune_gets_its_meetings_in_the_api_and_on_the_ordinary_page(tmp_path: Path):
    found = api.kommuner_of(open_readonly(load(build_with(tmp_path, whole(tmp_path)).write(tmp_path / "builds"), tmp_path / "served")))
    mine = found["0301"]["meetings"]
    assert [(m["kind"], m["body"], m["matters"], m["read_on"]) for m in mine] == [("coming", "Formannskapet", ["Årsbudsjett 2027"], "2026-12-26"), ("coming", "Eldrerådet", [], "2026-12-26"), ("held", "Kommunestyret", ["Tilstandsrapport skole"], "2026-12-26")]
    assert all(other["meetings"] == [] for code, other in found.items() if code != "0301")
    text = "".join(plainpages._meetings(found["0301"], "Oslo"))
    assert "Årsbudsjett 2027" in text and "3 saker på sakslisten. 1 av dem vises her" in text and "Ikke validert" in text and mine[0]["url"] in text


def test_the_build_looks_again_and_stops_at_a_name(tmp_path: Path):
    with pytest.raises(BuildFailed, match="points to a person"):
        build_with(tmp_path, whole(tmp_path, lambda rows: rows[0]["matters"].append("Bolig for Kari Nordmann"))).write(tmp_path / "builds")


def test_the_ordinary_page_says_when_programs_are_turned_away():
    for why, words in plainpages.STOPPED.items():
        assert words in "".join(plainpages._meetings({"meetings": [], "own_sources": [{"kind": "meetings", "stopped_by": why}]}, "Oslo"))
        assert words in (SRC / "meetings.js").read_text("utf-8"), "the page and the ordinary page say the same"
    assert plainpages._meetings({"meetings": [], "own_sources": [{"kind": "meetings", "stopped_by": None}]}, "Oslo") == []


STAND_IN = """
const flat = c => c == null || c === false ? "" : Array.isArray(c) ? c.map(flat).join(" ") : typeof c === "object" ? flat(c.children) + (c.attrs && c.attrs.href ? "<" + c.attrs.href + ">" : "") : String(c);
const el = (tag, attrs, ...children) => ({ attrs, children }), outside = (to, words) => el("a", { href: to }, words), number = String, day = t => t, toClipboard = async () => true, notReviewed = () => "[Ikke validert]";
"""


def drawn(meeting_rows, sources, today: str) -> str:
    script = STAND_IN + (SRC / "meetings.js").read_text("utf-8") + f"\nconst made = politicalMeetings('Prøve', {json.dumps(meeting_rows)}, {json.dumps(sources)}, '{today}'); console.log(made ? flat(made) : 'NOTHING');"
    return subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout


@needs_node
def test_the_page_goes_by_the_readers_day_and_says_what_it_leaves_out():
    rows = [{**r, "read_on": "2026-12-26"} for r in meetings.meetings_of("0301", PAGE, date(2026, 12, 26), site())]
    text = drawn(rows, [{"kind": "meetings", "url": PAGE, "found_on": PAGE, "stopped_by": None}], "2026-12-26")
    assert text.index("Neste møter") < text.index("Formannskapet") < text.index("Nylig behandlet") < text.index("Tilstandsrapport skole")
    assert "3 saker på sakslisten" in text and "2 saker til er ikke vist her" in text and "ingen har kontrollert utvalget" in text and "[Ikke validert]" in text and "mailto:" not in text
    later = drawn(rows, [], "2027-01-15")
    assert later.index("Eldrerådet") < later.index("Nylig behandlet") < later.index("Årsbudsjett 2027") and "Tilstandsrapport" not in later, "a meeting that has been is no longer a coming one"


@needs_node
@pytest.mark.parametrize("why", ["system", "leads_on", "own_site"])
def test_a_kommune_that_turns_programs_away_is_said_to_and_the_reader_gets_a_letter(why):
    text = drawn([], [{"kind": "meetings", "url": PAGE, "found_on": "https://www.prove.kommune.no/", "stopped_by": why}], "2026-12-26")
    assert "stenger" in text and "Du sender den selv" in text and "mailto:?subject=" in text and ("robots.txt" in text) is (why == "own_site")
    assert ("leverandøren" in text) is (why != "own_site"), "a supplier is named only where it is the supplier's system"
    assert drawn([], [{"kind": "meetings", "url": PAGE, "found_on": PAGE, "stopped_by": None}], "2026-12-26").strip() == "NOTHING"


@needs_node
@pytest.mark.parametrize(("host", "named"), [("prod01.elementscloud.no", True), ("innsynpluss.onacos.no", True), ("opengov.360online.com", True), ("innsyn.onacos.no", False), ("prove.documaster.no", False)])
def test_the_letter_names_robots_txt_only_where_it_was_read(host, named):
    text = drawn([], [{"kind": "meetings", "url": f"https://{host}/moter", "found_on": PAGE, "stopped_by": "system"}], "2026-12-26")
    assert "stenger for programmer" in text and ("robots.txt" in text) is named
