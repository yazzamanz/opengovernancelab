"""Hearings and consultations a reader can answer: the two readers, the project's own reading, and the page (issues #121, #162)."""

from __future__ import annotations

import csv
import json
import re
import shutil
import sqlite3
import subprocess
from pathlib import Path

import pytest
from ogl_publish.api import hearings_of
from ogl_publish.steps.hearings import DUTY_SECTIONS, SUBJECTS, Reader
from regjeringen import feed, report
from regjeringen.__main__ import NAMES_A_PERSON
from regjeringen.__main__ import main as regjeringen_main
from regjeringen.__main__ import run_feed, run_fetch_list
from stortinget.__main__ import run_hearing_list
from test_portal_start import STAND_IN
from test_stortinget_hearings import SESSION, Source

ROOT = Path(__file__).parents[1]
NODE = shutil.which("node")
ITEM = ("<item><link>https://www.regjeringen.no/no/dokumenter/horing-om-proving/id{n}/?utm_source=regjeringen.no&amp;utm_medium=rss</link><title>Høring - {n}</title>"
        "<description>Departementet  sender på høring.</description><pubDate>{date}</pubDate></item>")


def rss(*items: str, describes: str = feed.DESCRIBES) -> bytes:
    return ("\ufeff<?xml version=\"1.0\" encoding=\"utf-8\"?>\n<rss version=\"2.0\"><channel><description>" + describes + "</description>" + "".join(items) + "</channel></rss>").encode("utf-8")


TWO = rss(ITEM.format(n=7, date="Mon, 21 Dec 2026 15:59:23 +0100"), ITEM.format(n=9, date="Tue, 22 Dec 2026 00:10:00 +0100"))


OPEN = (200, b"User-agent: *\nDisallow: /sok/\nDisallow: /*?uid=\n")


def test_the_feed_is_one_request_and_gives_the_newest_first_without_a_deadline(tmp_path: Path):
    asked = []
    manifest = run_feed(tmp_path, get=lambda address: asked.append(address) or TWO, robots=lambda address: asked.append(address) or OPEN)
    rows = [json.loads(line) for line in (tmp_path / "consultation_feed.jsonl").read_text("utf-8").splitlines()]
    assert asked == [feed.ROBOTS, feed.URL] and manifest["ok"] and manifest["licence"]["verified"] is False
    assert [(r["id"], r["published"]) for r in rows] == [("regjeringen:consultation:9", "2026-12-22"), ("regjeringen:consultation:7", "2026-12-21")]
    assert rows[0]["url"] == "https://www.regjeringen.no/no/dokumenter/horing-om-proving/id9/"   # without what the feed adds to count its readers
    assert rows[0]["summary"] == "Departementet sender på høring." and not any("deadline" in k for k in rows[0])


@pytest.mark.parametrize("body", [
    b"<!DOCTYPE html><html><head><title>Just a moment...</title></head></html>",   # the site asks the client to prove it is a browser
    rss(), rss(ITEM.format(n=1, date="Mon, 21 Dec 2026 15:59:23 +0100"), describes=""), rss(ITEM.format(n=1, date="i går")),
    rss(ITEM.format(n=1, date="Mon, 21 Dec 2026 15:59:23 +0100").replace("www.regjeringen.no/no/dok", "example.org/no/dok"))])
def test_anything_but_the_feed_stops_the_run_and_writes_nothing(tmp_path: Path, body: bytes, monkeypatch: pytest.MonkeyPatch):
    with pytest.raises(report.SourceError):
        run_feed(tmp_path / "out", get=lambda address: body, robots=lambda address: OPEN)
    assert not (tmp_path / "out").exists()
    monkeypatch.setattr(run_feed, "__defaults__", (lambda address: body, None, lambda address: OPEN))
    assert regjeringen_main(["consultation-feed", "--out", str(tmp_path / "out")]) == 2


@pytest.mark.parametrize("answer, why", [
    ((403, b""), "HTTP 403"), ((404, b""), "HTTP 404"), ((302, b""), "HTTP 302"), ((503, b""), "HTTP 503"), ((None, b""), "did not answer"),
    ((200, b"<!DOCTYPE html><html><head><title>Just a moment...</title></head></html>"), "a page came"),
    ((200, b""), "no rules for every program"), ((200, b"User-agent: SomeoneElse\nDisallow: /\n"), "no rules for every program"),
    ((200, b"User-agent: *\nDisallow: /\n"), "Disallow: /"),
    ((200, b"User-agent: *\nDisallow: /no/rss/\nAllow: /no/rss/Rss/2581966/\n"), "Disallow: /no/rss/"),
    ((200, b"User-agent: *\nDisallow: /*documenttype=\n"), "documenttype"),   # the feed writes documentType: not a permission
    ((200, b"User-agent: *\nDisallow: /*?documenttype=dokumenter/h%C3%B8ringer$\n"), "documenttype"),
    ((200, b"User-agent: *\nDisallow:\n\nUser-agent: opengovernancelab\nDisallow: /no/\n"), "Disallow: /no/")])
def test_the_feed_is_not_asked_for_when_robots_txt_closes_it_or_leaves_a_doubt(tmp_path: Path, answer, why):
    asked = []
    with pytest.raises(report.SourceError, match="the feed was not asked for") as stopped:
        run_feed(tmp_path / "out", get=lambda address: asked.append(address) or TWO, robots=lambda address: answer)
    assert why in str(stopped.value) and asked == [] and not (tmp_path / "out").exists()


@pytest.mark.parametrize("text", ["User-agent: *\nDisallow:\n", "User-agent: *\nDisallow: /*?uid=\nDisallow: /no/rss$\n",
                                  "User-agent: SomeoneElse\nDisallow: /\n\nUser-agent: *\nDisallow: /sok/\n"])
def test_the_feed_is_asked_for_when_robots_txt_closes_nothing_that_fits(text):
    assert feed.closed_by(200, text.encode("utf-8"), report.AGENT) is None


def test_the_list_of_hearings_is_one_request_and_does_not_say_who_took_part(tmp_path: Path):
    source = Source()
    manifest = run_hearing_list(tmp_path, SESSION, get=source)
    rows = [json.loads(line) for line in (tmp_path / f"stortinget_hearing_list_{SESSION}.jsonl").read_text("utf-8").splitlines()]
    assert len(source.asked) == 1 and manifest["hearings"] == len(rows) == 2 and manifest["ok"]
    assert not {"programme", "inputs", "organisations_on_the_programme"} & set(rows[0]) and rows[0]["input_deadline"] and len(rows[0]["cases"]) == 2


LAWS = [{"id": f"law:{n}", "kind": "law", "lov_id": n, "title": title, "short_title": short} for n, title, short in (
    ("2005-06-17-64", "Lov om barnehager (barnehageloven)", "Barnehageloven – bhl"), ("2008-06-27-71", "Lov om planlegging og byggesaksbehandling", "Plan- og bygningsloven – pbl"),
    ("2005-05-20-28", "Lov om straff", "Straffeloven – strl"), ("1967-02-10-0", "Lov om behandlingsmåten", "Forvaltningsloven – fvl"), ("2025-06-20-81", "Lov om saksbehandlingen", "Forvaltningsloven – fvl"))]
WROTE = {"generated_by": {"model": "Prøvemodell", "version": "1"}, "drafted": "2026-12-19"}
SERVICES = [{"id": service, "label": service, **WROTE} for service in {s for _, s in SUBJECTS}]
READER = Reader(LAWS, SERVICES, {"law:2005-06-17-64": DUTY_SECTIONS, "law:2005-05-20-28": DUTY_SECTIONS - 1})



def test_a_bill_is_tied_to_a_law_by_the_name_in_round_brackets_also_when_the_title_ends_in_a_square_one():
    """Issue #1313: Prop. 32 L names arbeids- og velferdsforvaltningsloven, and Lovdata's pack titles that law with a second name in square
    brackets after it. Both titles are as the sources write them; the second bill is Prop. 34 L, which was tied already."""
    laws = [{"id": "law:2006-06-16-20", "kind": "law", "lov_id": "2006-06-16-20", "short_title": "Nav-loven",
             "title": "Lov om arbeids- og velferdsforvaltningen (arbeids- og velferdsforvaltningsloven) [Nav-loven]"},
            {"id": "law:1995-02-24-12", "kind": "law", "lov_id": "1995-02-24-12", "title": "Lov om helligdager og helligdagsfred", "short_title": "Helligdagsfredloven"}]
    reader = Reader(laws, [], None)
    nav = reader.read("Endringer i arbeids- og velferdsforvaltningsloven (behandlingsansvar i arbeids- og velferdsforvaltningen)")["laws"]
    holy = reader.read("Endringer i lov om helligdager og helligdagsfred  (unntak for kinoforestillinger)")["laws"]
    assert [(law["document_id"], law["as_written"]) for law in nav] == [("law:2006-06-16-20", "arbeids- og velferdsforvaltningsloven")]
    assert [law["document_id"] for law in holy] == ["law:1995-02-24-12"]
    assert [law["document_id"] for law in reader.read("Lov om arbeids- og velferdsforvaltningen")["laws"]] == ["law:2006-06-16-20"]


# Issue #1272. Titles of acts as Lovdata's packs give them on 29 Dec 2026, and titles of consultations as the list regjeringen.no
# gives them (core/connectors/regjeringen/saved/2026-12-25.csv).
ACTS = [{"id": f"{kind}:{n}", "kind": kind, "lov_id": n, "title": title, "short_title": short} for kind, n, title, short in (
    ("forskrift", "1997-02-28-153", "Forskrift om kringkasting og audiovisuelle bestillingstjenester mv. (kringkastingsforskriften)", "Kringkastingsforskriften"),
    ("forskrift", "2026-12-14-2792", "Forskrift om endring i forskrift om kringkasting og audiovisuelle bestillingstjenester mv. (kringkastingsforskriften)", "Endr. i kringkastingsforskriften"),
    ("forskrift", "2023-10-13-1632", "Forskrift om fosterhjem", None),
    ("forskrift", "2026-11-24-2506", "Forskrift om endring i forskrift om fosterhjem", None),
    ("forskrift", "2020-04-15-798", "Forskrift om utdanningsstøtte", None),
    ("forskrift", "2021-12-16-3738", "Forskrift om tilskudd til frivillig aktivitet og historieformidling på forsvars- og sikkerhetsområdet", None),
    ("forskrift", "2017-01-06-13", "Forskrift om opptak til høgare utdanning", None),
    ("forskrift", "2025-09-11-1850", "Forskrift om opptak til høgare utdanning (opptaksforskrifta)", "Opptaksforskrifta"),
    ("forskrift", "2026-03-06-352", "Forskrift om lov om militær politimyndighets anvendelse for Jan Mayen", None),
    ("forskrift", "2007-12-20-1723", "Forskrift om målenheter og måling", None),
    ("law", "2023-11-24-85", "Lov om militær politimyndighet (militærpolitiloven)", "Militærpolitiloven"),
    ("law", "2007-06-29-88", "Lov om register for frivillig virksomhet", "Frivillighetsregisterloven"))]


@pytest.mark.parametrize(("title", "acts"), [
    ("Høring - forslag til endringer i kringkastingsforskriften", ["forskrift:1997-02-28-153"]),   # the act that changes it has the name too, and is not read
    ("Høring om endringer i forskrift om fosterhjem", ["forskrift:2023-10-13-1632"]),
    ("Forslag til endring i forskrift 16. desember 2021 nr. 3738 om tilskudd til frivillig aktivitet på forsvars- og sikkerhetsområdet", ["forskrift:2021-12-16-3738"]),
    ("Høyring med forslag om endringar i spesielle opptakskrav i opptaksforskrifta", ["forskrift:2025-09-11-1850"]),
    ("Ny forskrift om lov om militær politimyndighets anvendelse for Jan Mayen", ["forskrift:2026-03-06-352", "law:2023-11-24-85"]),   # the law in the title is kept
    # rightly untied: the whole title goes on to words the act's title does not have, so another act may be meant
    ("Høring forskrift om endring i forskrift om utdanningsstøtte 2026-2027", []),
    # rightly untied: two regulations have this title
    ("Høyring Forslag om endringar i forskrift om opptak til høgare utdanning", []),
    # rightly untied: a day without a number, and a title Lovdata spells otherwise («målenheter»)
    ("Høring - forslag til endringer i finansiering av Justervesenets tilsyn, regulert i forskrift 20. desember 2007 om måleenheter og måling", [])])
def test_a_consultation_is_tied_to_a_central_regulation_only_by_a_name_that_fits_one(title, acts):
    assert [law["document_id"] for law in Reader(ACTS, [], None).read(title, None)["laws"]] == acts


@pytest.mark.parametrize(("title", "cause"), [
    ("Høring - forslag til endringer i kringkastingsforskriften", None),
    ("Høyring Forslag om endringar i forskrift om opptak til høgare utdanning", "name_fits_several"),
    ("Høring – forslag til ny lov om Frivillighetsregisteret og nye forskrifter til loven mv.", "new_act"),
    ("Høring - forslag til ny postlov", "new_act"),
    ("Høring - endringer i Solvens II-direktivet", "eu_act"),
    ("Høyring av REMIT-forordninga (2024)", "eu_act"),
    ("Høring - endringer i eiendomsmeglingsforskriften", "act_not_found"),   # Lovdata's title is «Forskrift om eiendomsmegling», with no name in brackets
    ("Høring forskrift om endring i forskrift om utdanningsstøtte 2026-2027", "act_not_found"),
    ("Høring – forslag til endringer i plan- og bygningslovgivningen om regulering av korttidsutleie", "body_of_law"),
    ("Høring: Forslag til lov- og forskriftsendringer om nasjonale e-helseløsninger, behandling av helseopplysninger, smittevern m.m", "body_of_law"),
    ("Høring – NOU 2026: 16 En mer treffsikker bostøtte", "report"),
    ("Høring - Strategi for besøkssentre for natur 2027-2037", "report"),
    ("Høring - gulv for risikovekting av boliglån og næringseiendomslån", "no_act_named")])
def test_a_consultation_without_a_law_or_regulation_says_why_and_the_reason_ties_nothing(title, cause):
    found = Reader(ACTS, [], None).read(title, None)
    assert found["untied_because"] == cause and bool(found["laws"]) == (cause is None) and found["review_status"] == "unreviewed"

@pytest.mark.parametrize(("text", "concerns", "words", "services", "laws"), [
    ("La kommunene selv regulere konsum", True, ["kommunene"], [], []),
    ("Kommunal- og distriktsdepartementet sender på høring", False, [], [], []),                 # the name of a ministry is no sign
    ("Statsbudsjettet (kapitler fordelt til kommunal- og forvaltningskomiteen)", False, [], [], []),
    ("Lovfestet rett til barnehageplass", True, [], ["barnehageplass"], []),
    ("Endringer i barnehagelova", True, [], [], ["law:2005-06-17-64"]),                          # the other written standard; a law's name is no word for a service
    ("Endringer i straffeloven", False, [], [], ["law:2005-05-20-28"]),                          # named, but with too few marked sections to be a sign
    ("Endringer i plan- og bygningslovens regler", False, [], [], ["law:2008-06-27-71"]),
    ("Endringer i forvaltningsloven", False, [], [], []),                                        # two laws have the name, so it names neither
    ("Opptak ved høgskolen og Politihøgskolen", False, [], [], []),
    ("Vold og trusler i norsk skole", True, [], ["skole"], [])])
def test_what_may_concern_kommuner_is_read_from_the_words_and_says_which(text, concerns, words, services, laws):
    found = READER.read(text, None)
    assert (found["may_concern_kommuner"], found["kommune_words"], [s["word"] for s in found["service_words"]], [law["document_id"] for law in found["laws"]]) == (concerns, words, services, laws)
    assert found["review_status"] == "unreviewed"


GRUNNSKOLE, UPPER = "service_type:grunnskoleopplaering", "service_type:videregaaende-opplaering"


@pytest.mark.parametrize(("title", "services"), [
    ("Representantforslag om justering av fraværsreglene i videregående skole", [UPPER]),   # storting:hearing:10005622, as written (issue #1188)
    ("Fleire elevplassar ved vidaregåande skular", [UPPER]),
    ("Inntak til den videregående skolen", [UPPER]),
    ("Rettar for elevane i den vidaregåande skulen", [UPPER]),
    ("Fravær for skoleelever på videregående skoler", [UPPER]),
    ("Leksehjelp i grunnskolen og i videregående skole", [GRUNNSKOLE, UPPER]),
    ("Mobilbruk i grunnskole og videregående skole", [GRUNNSKOLE, UPPER]),
    ("Fysisk aktivitet i grunn- og videregående skole", [GRUNNSKOLE, UPPER]),
    ("Skole og videregående opplæring", [GRUNNSKOLE, UPPER]),
    ("Elever og lærlinger i videregående opplæring", [GRUNNSKOLE, UPPER])])
def test_upper_secondary_school_is_not_read_as_grunnskole(title, services):
    assert sorted(s["service_type_id"] for s in READER.read(title)["service_words"]) == sorted(services)


def test_every_word_for_a_service_belongs_to_a_service_of_the_draft_list():
    listed = [json.loads(line)["id"] for line in (ROOT / "core/publish/drafts/service_types.jsonl").read_text("utf-8").splitlines()]
    assert {service for _, service in SUBJECTS} <= {"service_type:" + name.removeprefix("service-type-") for name in listed}


def view(tmp_path: Path, function: str, *arguments) -> str:
    path = tmp_path / "argument.json"
    path.write_text(json.dumps({"__args": arguments}), "utf-8")
    done = subprocess.run([NODE, str(ROOT / "tests" / "portal_view_run.js"), str(ROOT / "site" / "portal" / "src"), function, str(path)], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr

    def text(node) -> str:
        return node if isinstance(node, str) else "".join(map(text, node["children"]))
    return text(json.loads(done.stdout))


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
def test_open_is_read_from_the_deadline_and_the_readers_clock_not_from_stortingets_word(tmp_path: Path):
    row = {"written": True, "cancelled": False, "state_as_written": "Aktiv", "input_deadline": "2027-01-07T23:59:00+01:00", "start": None, "request_deadline": None, "committee": "Helsekomiteen",
           "url": "https://www.stortinget.no/h", "cases": [{"title": "Sak", "reference": None, "url": None}], **READER.read("La kommunene bestemme")}
    before, minute_after = 1799276400000, 1799362741000   # midnight in Oslo at the start of 7 January 2027, and one second after the deadline
    assert "Frist 7.1.2027 kl. 23.59" in view(tmp_path, "stortingItem", row, before) and "i dag" in view(tmp_path, "stortingItem", row, before)
    closed = view(tmp_path, "stortingItem", row, minute_after)
    assert "Fristen var 7.1.2027 kl. 23.59" in closed and "i dag" not in closed
    assert "Kan angå kommuner Ikke validert teksten nevner «kommunene»." in closed
    assert "avlyst" in view(tmp_path, "stortingItem", {**row, "cancelled": True}, before)


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
def test_a_sign_from_the_list_of_services_says_which_model_wrote_the_list(tmp_path: Path):
    """The list is a model's (issue #495), so the page says so beside the row that uses it, and only there (AGENTS.md rule 4)."""
    said = "Tjenestelisten er skrevet av KI (Prøvemodell 1, 19.12.2026)."
    assert said in view(tmp_path, "(h => el('div', {}, kommuneSigns(h)))", READER.read("Lovfestet rett til barnehageplass", None))
    assert "av KI" not in view(tmp_path, "(h => el('div', {}, kommuneSigns(h)))", READER.read("La kommunene selv regulere konsum", None))


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
def test_an_oral_hearing_says_which_deadline_is_which_and_when_one_is_over(tmp_path: Path):
    row = {"written": False, "cancelled": False, "input_deadline": "2027-01-08T10:00:00+01:00", "request_deadline": "2027-01-04T10:00:00+01:00", "start": "2027-01-12T00:00:00+01:00",
           "committee": "Helsekomiteen", "url": "https://www.stortinget.no/h", "cases": [{"title": "Sak", "reference": None, "url": None}], **READER.read("Endringer i straffeloven")}
    third, fifth = 1798930800000, 1799103600000   # midnight in Oslo at the start of 3 and of 5 January 2027
    shown = view(tmp_path, "stortingItem", row, third)
    assert "Frist for skriftlig innspill 8.1.2027 kl. 10.00" in shown and "Be om å delta innen 4.1.2027 kl. 10.00 (i morgen)" in shown and "muntlig høring 12.1.2027" in shown
    assert "fristen for å be om å delta var 4.1.2027 kl. 10.00" in view(tmp_path, "stortingItem", row, fifth)
    assert "Holdes 12.1.2027" in view(tmp_path, "stortingItem", {**row, "input_deadline": None}, third)
    # The names of laws are the program's reading too, also on a row that is not marked for kommuner.
    assert "Kan angå kommuner" not in shown and "Lover teksten nevner: straffeloven (9 mulige kommuneplikter). Ikke validert" in shown


def test_the_build_script_goes_on_without_the_feed_and_not_without_stortinget():
    script = (ROOT / "scripts" / "netlify_build.sh").read_text("utf-8")
    assert script.index("--list-only") < script.index("-m regjeringen consultation-feed") < script.index("-m ogl_publish build")
    assert ': > "$HEARDIR/consultation_feed.jsonl"' in script and "OGL_HEARINGS_DIR" in script


LIST = ("\ufeffHøringsnavn;Url;Departement;Utsendt;Frist;Dager;Status\r\n" + "\r\n".join(
    f"{title};https://www.regjeringen.no/no/dokumenter/horing/id{n}/;Finansdepartementet;{sent};{deadline};1;{status}" for n, title, sent, deadline, status in (
        (1, "Gammel", "2020-01-06", "2020-04-06", "Under behandling"), (2, "Åpen", "2026-12-01", "2027-03-01", "På høring"),
        (3, "Lang frist", "2025-10-01", "2026-01-15", "Ferdigbehandlet"), (4, "Uten frist", "2026-12-20", "", "På høring"),
        (5, "Uten dato", "", "2027-01-01", "På høring"))) + "\r\n").encode("utf-8")


def saved_list(tmp_path: Path, body: bytes = LIST, day: str = "2026-12-24") -> int:
    (tmp_path / "saved.csv").write_bytes(body)
    return regjeringen_main(["saved-list", str(tmp_path / "saved.csv"), "--saved-on", day, "--out", str(tmp_path / "out")])


def test_a_saved_list_gives_the_ministry_and_the_deadline_and_asks_for_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(report, "OPEN", lambda *a, **k: pytest.fail("a request was made"))
    assert saved_list(tmp_path) == 0
    rows = [json.loads(line) for line in (tmp_path / "out" / "consultation_list.jsonl").read_text("utf-8").splitlines()]
    assert [(r["page_id"], r["published"], r["deadline"]) for r in rows] == [("4", "2026-12-20", None), ("2", "2026-12-01", "2027-03-01"), ("3", "2025-10-01", "2026-01-15")]
    assert all(r["ministry"] == "Finansdepartementet" and r["list_saved"] == "2026-12-24" and r["summary"] is None for r in rows)
    manifest = json.loads((tmp_path / "out" / "consultation_list.manifest.json").read_text("utf-8"))
    assert manifest["rows_in_the_list"] == 5 and manifest["left_out_without_a_date_sent"] == ["regjeringen:consultation:5"]
    assert manifest["deadline_on_or_after_the_day_saved"] == 1 and manifest["without_a_deadline"] == 1 and manifest["requests"] == 0


def test_a_challenge_page_saved_by_mistake_writes_nothing_and_a_wrong_day_is_refused(tmp_path: Path):
    assert saved_list(tmp_path, b"<!DOCTYPE html><html><head><title>Just a moment...</title></head></html>") == 2 and not (tmp_path / "out").exists()
    assert saved_list(tmp_path, day="2026-12-10") == 1   # the list holds a consultation sent after that day
    with pytest.raises(SystemExit):
        saved_list(tmp_path, day="2999-01-01")


def test_the_saved_list_in_the_repository_reads_whole(tmp_path: Path):
    newest = sorted((ROOT / "core/connectors/regjeringen/saved").glob("*.csv"))[-1]
    assert regjeringen_main(["saved-list", str(newest), "--saved-on", newest.stem, "--out", str(tmp_path)]) == 0
    ids = set(re.findall(r"/id(\d+)/", newest.read_text("utf-8")))
    assert len(ids) > 5000 and not ids & NAMES_A_PERSON   # neither in the file kept here


def test_a_consultation_whose_title_names_a_private_person_is_left_out_and_counted(tmp_path: Path):
    body = LIST.replace(b"/id2/", f"/id{min(NAMES_A_PERSON)}/".encode())
    assert saved_list(tmp_path, body) == 0
    assert "Åpen" not in (tmp_path / "out" / "consultation_list.jsonl").read_text("utf-8")
    assert json.loads((tmp_path / "out" / "consultation_list.manifest.json").read_text("utf-8"))["left_out_because_the_title_names_a_private_person"] == 1


def open_hearing(number: int, title: str, deadline: str, **more) -> dict:
    return {"id": f"storting:hearing:{number}", "written": True, "cancelled": False, "state_as_written": "Aktiv", "input_deadline": deadline, "start": None, "request_deadline": None, "committee": "Utdanningskomiteen",
            "url": f"https://www.stortinget.no/h{number}", "cases": [{"title": title, "reference": None, "url": None}], **READER.read(title), **more}


KINDERGARTEN = READER.read("Lovfestet rett til barnehageplass")["service_words"][0]["service_type_id"]
TODAY = 1799000000000   # 3 January 2027
ON_KOMMUNE = "(function (body, chosen, own, now) { const p = kommuneHearings(body, chosen, [{ id: '%s', service_area_id: 'area:b' }], [{ id: 'area:b', label: 'Barnehage' }], own, now); return p && p.section; })" % KINDERGARTEN


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
def test_the_kommune_page_shows_the_open_hearings_that_may_concern_kommuner_with_its_own_figure(tmp_path: Path):
    rows = [open_hearing(1, "Lovfestet rett til barnehageplass", "2027-01-07T23:59:00+01:00"), open_hearing(2, "Endringer i straffeloven", "2027-01-08T23:59:00+01:00"),
            open_hearing(3, "La kommunene selv regulere konsum", "2027-01-02T23:59:00+01:00"), open_hearing(4, "La kommunene bestemme", "2027-01-09T23:59:00+01:00", cancelled=True)]
    body = {"data": {"storting_hearings": rows, "ministry_consultations": None, "sessions_read": ["2026-2027"]}}
    own = {"area:b": [{"net": 1000, "year": "2025", "net_share_of_kommune_net_pct": 5}]}
    said = view(tmp_path, ON_KOMMUNE, body, {"code": "0301", "name": "Oslo"}, own, TODAY)
    assert "Stortinget har 1 høring med åpen frist som kan angå kommuner. Den første fristen er 7.1.2027 kl. 23.59" in said and "Oslo brukte: Barnehage, netto" in said and "i 2025 (SSB)" in said
    assert "At høringen gjelder dette, er foreslått ut fra ordene i teksten og tjenestelisten fra KI (Prøvemodell 1, 19.12.2026). Ikke validert" in said
    assert "straffeloven" not in said and "regulere konsum" not in said and "bestemme" not in said   # not marked, out of time, called off
    assert "Ikke validert" in said and "Vi fikk ikke hentet høringene fra departementene" in said and "Listen er lik for alle kommuner" in said
    assert "Oslo" not in view(tmp_path, ON_KOMMUNE, body, None, {}, TODAY)   # every kommune together has no figure of its own
    assert "brukte" not in view(tmp_path, ON_KOMMUNE, body, {"code": "0301", "name": "Oslo"}, {}, TODAY)   # no figure from SSB, none said


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
def test_a_kommune_page_without_open_hearings_or_without_an_answer_says_so(tmp_path: Path):
    empty = {"data": {"storting_hearings": [], "ministry_consultations": [], "sessions_read": []}}
    assert "Vi fant ingen høringer i Stortinget med åpen frist" in view(tmp_path, ON_KOMMUNE, empty, None, {}, TODAY)
    assert "Vi fikk ikke hentet høringene akkurat nå" in view(tmp_path, ON_KOMMUNE, {"failed": True}, None, {}, TODAY)


NOW = "(function (body, kommune, now) { return openHearings(body, kommune, now); })"


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
def test_the_front_page_shows_the_three_open_hearings_with_the_nearest_deadline(tmp_path: Path):
    rows = [open_hearing(1, "Endringer i sjøloven", "2027-01-02T23:59:00+01:00"), open_hearing(2, "Endringer i straffeloven", "2027-01-04T23:59:00+01:00"),
            open_hearing(3, "Endringer i tolloven", "2027-01-05T23:59:00+01:00"), open_hearing(4, "La kommunene bestemme", "2027-01-06T23:59:00+01:00"),
            open_hearing(5, "La kommunene selv regulere konsum", "2027-01-07T23:59:00+01:00")]
    body = {"data": {"storting_hearings": rows, "ministry_consultations": None, "sessions_read": ["2026-2027"]}}
    everyone = view(tmp_path, NOW, body, False, TODAY)
    assert "Stortinget har 4 høringer med åpen frist. Her er de 3 med kortest frist." in everyone and "Frist 4.1.2027 kl. 23.59" in everyone
    assert "sjøloven" not in everyone and "regulere konsum" not in everyone   # out of time; the fourth
    assert everyone.index("straffeloven") < everyone.index("tolloven") < everyone.index("bestemme") and "Ikke validert" not in everyone
    assert "Vi fikk ikke hentet høringene fra departementene" in everyone and "Se alle høringene" in everyone
    kommune = view(tmp_path, NOW, body, True, TODAY)
    assert "2 høringer med åpen frist som kan angå kommuner." in kommune and "Ikke validert" in kommune and "straffeloven" not in kommune and "regulere konsum" in kommune
    assert "Vi fant ingen høringer i Stortinget med åpen frist." in view(tmp_path, NOW, {"data": {"storting_hearings": [], "ministry_consultations": []}}, False, TODAY)


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
def test_a_law_and_a_service_show_the_open_hearings_that_lead_to_them_and_nothing_when_none_does(tmp_path: Path):
    rows = [open_hearing(1, "Lovfestet rett til barnehageplass", "2027-01-07T23:59:00+01:00"), open_hearing(2, "Rett til barnehageplass for flere", "2027-01-02T23:59:00+01:00"),
            open_hearing(3, "Endringer i en lov", "2027-01-08T23:59:00+01:00", laws=[{"document_id": "law:1", "as_written": "en lov", "duty_sections": None}])]
    body = {"data": {"storting_hearings": rows, "ministry_consultations": None}}
    about = "(function (kind, id, body, now) { return hearingsAbout(body, kind, id, now) || el('p', {}, 'INGEN'); })"
    service = view(tmp_path, about, "service", KINDERGARTEN, body, TODAY)
    assert "Høringer som kan gjelde tjenesten" in service and "Lovfestet rett" in service and "for flere" not in service and "Endringer i en lov" not in service and "Ikke validert" in service
    law = view(tmp_path, about, "law", "law:1", body, TODAY)
    assert "Høringer som nevner loven" in law and "Endringer i en lov" in law and "barnehageplass" not in law
    assert view(tmp_path, about, "law", "law:2", body, TODAY) == "INGEN"


AREAS = {"service_type:barnehageplass": "service_area:barnehage", "service_type:plass-i-sykehjem": "service_area:omsorgstjenester"}
BY_AREA = Reader(LAWS, [{**s, "service_area_id": AREAS.get(s["id"])} for s in SERVICES], {"law:2005-06-17-64": DUTY_SECTIONS})


def test_a_word_for_a_service_says_the_service_area_and_null_where_the_service_has_none():
    assert [(s["word"], s["service_area_id"]) for s in BY_AREA.read("Barnehageplass, sykehjem og støtte til pårørende")["service_words"]] == [
        ("Barnehageplass", "service_area:barnehage"), ("sykehjem", "service_area:omsorgstjenester"), ("pårørende", None)]


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
def test_a_topic_lists_the_open_hearings_on_its_laws_and_on_the_services_of_its_area_and_says_why(tmp_path: Path):
    """Issue #1022: barnehage said that none was found while one on barnehageplass was open."""
    def row(number: int, title: str, deadline: str) -> dict:
        return {**open_hearing(number, title, deadline), **BY_AREA.read(title)}
    rows = [row(1, "Lovfestet rett til barnehageplass", "2027-01-19T23:59:00+01:00"), row(2, "Barnehageplass til alle", "2027-01-02T23:59:00+01:00"),
            row(3, "Endringer i barnehageloven", "2027-01-08T23:59:00+01:00"), row(4, "Støtte til pårørende", "2027-01-08T23:59:00+01:00")]
    body = {"data": {"storting_hearings": rows, "ministry_consultations": None}}
    shows = "(function (topic, body, now) { return topicPages.parts.lawsOf(topic, body, now); })"

    def page(laws: list[str], area: str | None, given: dict | None = body) -> str:
        return view(tmp_path, shows, {"laws": [{"id": law, "title": "En lov", "short_title": None} for law in laws], "service_area_id": area}, given, TODAY)
    kindergarten = page(["law:2005-06-17-64"], "service_area:barnehage")
    assert "Åpne høringer på området" in kindergarten and "Vi fant ingen" not in kindergarten and "til alle" not in kindergarten and "pårørende" not in kindergarten   # the second is over
    assert kindergarten.index("Endringer i barnehageloven") < kindergarten.index("Lovfestet rett")   # the nearest deadline first
    assert "«barnehageplass» kan høre til tjenesten" in kindergarten and "Lover teksten nevner: barnehageloven" in kindergarten and "Tjenestelisten er skrevet av KI" in kindergarten
    assert kindergarten.count("Ikke validert") == 3   # over the list, and on each row
    care = page(["law:1"], "service_area:omsorgstjenester")
    assert "barnehage" not in care and "Vi fant ingen åpen høring som nevner lovene eller en tjeneste på området i tittelen eller omtalen. Det kan likevel finnes en." in care
    no_area = page(["law:1"], None)   # a service without an area, and a topic without one, are not the same area
    assert "Åpne høringer om lovene" in no_area and "pårørende" not in no_area and "nevner lovene i tittelen" in no_area
    assert "Høringene er ikke med akkurat nå." in page(["law:1"], None, None)


def test_the_front_page_and_the_page_of_the_stortings_decisions_ask_for_them():
    source = ROOT / "site" / "portal" / "src"
    assert 'hearingsNow(answer, FIRST_THING[role] === "kommune")' in (source / "front.js").read_text("utf-8") and "hearingsNow(answer, false)" in (source / "storting.js").read_text("utf-8")


def consultation(number: int, title: str, deadline: str | None, **more) -> dict:
    return {"id": f"regjeringen:consultation:{number}", "title": title, "summary": None, "published": "2026-12-01", "url": f"https://www.regjeringen.no/id{number}/", "ministry": "Finansdepartementet",
            "deadline": deadline, "status_as_written": "På høring", "list_saved": "2026-12-25", **READER.read(title), **more}


LISTED = {"data": {"storting_hearings": [open_hearing(1, "Endringer i straffeloven", "2027-01-04T23:59:00+01:00"), open_hearing(2, "La kommunene bestemme", "2027-01-08T12:00:00+01:00")],
                   "ministry_consultations": [consultation(1, "Endringer i tolloven", "2027-01-08"), consultation(2, "Rett til barnehageplass", "2027-01-05"), consultation(3, "Ny skattelov", "2027-01-02"),
                                              consultation(4, "Siste dag", "2027-01-03")], "sessions_read": ["2026-2027"]}}


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
def test_a_ministrys_consultation_with_a_deadline_stands_among_the_hearings_by_its_deadline(tmp_path: Path):
    front = view(tmp_path, NOW, LISTED, False, TODAY)
    assert "Stortinget har 2 og departementene 3 høringer med åpen frist. Her er de 3 med kortest frist." in front
    assert front.index("Siste dag") < front.index("straffeloven") < front.index("barnehageplass") and "tolloven" not in front and "skattelov" not in front   # the last day counts; the day before does not
    assert "Frist 3.1.2027" in front and "i dag" in front and "Finansdepartementet · sendt ut 1.12.2026" in front
    assert "Listen har bare titler, så merket «kan angå kommuner» bygger bare på tittelen." in front
    assert "lagret 25.12.2026. Nye høringer og endrede frister etter den dagen er ikke med." in front and "Vi fikk ikke hentet" not in front
    kommune = view(tmp_path, ON_KOMMUNE, LISTED, {"code": "0301", "name": "Oslo"}, {}, TODAY)
    assert "Stortinget har 1 og departementene 1 høring med åpen frist som kan angå kommuner. Den første fristen er 5.1.2027 (om 2 dager)." in kommune
    about = "(function (kind, id, body, now) { return hearingsAbout(body, kind, id, now) || el('p', {}, 'INGEN'); })"
    service = view(tmp_path, about, "service", KINDERGARTEN, LISTED, TODAY)
    assert "Rett til barnehageplass" in service and "lagret 25.12.2026" in service and "Kilden oppgir ikke fristen" not in service


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
def test_a_consultation_from_the_feed_has_no_deadline_and_the_page_says_so(tmp_path: Path):
    fed = consultation(5, "La kommunene velge", None, ministry=None, status_as_written=None, list_saved=None)
    said = view(tmp_path, ON_KOMMUNE, {"data": {"storting_hearings": [], "ministry_consultations": [fed]}}, None, {}, TODAY)
    assert "Vi fant ingen høringer i Stortinget med åpen frist" in said and "uten oppgitt frist" in said and "Kilden oppgir ikke fristen" in said and "Lagt ut 1.12.2026" in said
    assert "lagret" not in said and "bare titler" not in said


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
def test_the_workbench_for_an_answer_has_the_ministrys_deadline(tmp_path: Path):
    matter = "(function (h, now) { const m = hearingAnswer.matterOf(h, now); return el('p', {}, m.whenIs + '|' + m.facts[0].text + '|' + (m.end ? m.end.text : '') + '|' + m.late + '|' + m.facts[0].refs[0].date); })"
    said = view(tmp_path, matter, LISTED["data"]["ministry_consultations"][1], TODAY)
    assert said.startswith("Frist|Finansdepartementet har sendt ut høringen «Rett til barnehageplass».|Fristen for innspill er 5.1.2027.|false|") and "lagret 25.12.2026" in said
    assert "|Fristen for innspill var 2.1.2027.|true|" in view(tmp_path, matter, LISTED["data"]["ministry_consultations"][2], TODAY)


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
@pytest.mark.parametrize("now, has, lacks", [(TODAY, "Siste dag", "Vi fant ingen"), (TODAY + 200 * 864e5, "Vi fant ingen høringer i Stortinget eller fra departementene med åpen frist.", "Siste dag")])
def test_the_role_page_says_the_day_the_list_was_saved_and_when_none_is_open(tmp_path: Path, now: float, has: str, lacks: str):
    parts = "\n;\n".join((ROOT / "site/portal/src" / name).read_text("utf-8") for name in ("core.js", "lists.js", "brief.js", "roles.js", "front.js", "history.js", "hearings.js"))
    api = "const api = async () => { throw"
    assert api in STAND_IN
    (tmp_path / "run.js").write_text(STAND_IN.replace(api, "const api = async path => { if (path === '/hearings') return " + json.dumps(LISTED) + "; throw") + parts + """
;(async () => { Date.now = () => NOW; const p = rolePage.parts("horingsinstans"); await p.done; process.stdout.write(JSON.stringify(text(p.nodes[1]))); })();""".replace("NOW", str(int(now))), "utf-8")
    done = subprocess.run([NODE, str(tmp_path / "run.js")], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr[-3000:]
    said = json.loads(done.stdout)
    assert has in said and lacks not in said and "lagret 25.12.2026" in said


# --- the day Stortinget's lists were read (issue #881) ----------------------------------------------------------------------

BY_LAW = [{"document_id": "law:1", "as_written": "en lov", "duty_sections": None}]
BOTH = "Høringene i Stortinget er lest 20.12.2026. Departementenes er fra listen hos regjeringen.no, lagret 25.12.2026. Nye høringer og endrede frister etter de dagene er ikke med."
READ = "Høringene i Stortinget er lest 20.12.2026. Nye høringer og endrede frister etter den dagen er ikke med."


def answer(day: str | None, sent: list | None = LISTED["data"]["ministry_consultations"]) -> dict:   # type: ignore[assignment]
    rows = [open_hearing(1, "Rett til barnehageplass i en lov", "2027-01-04T23:59:00+01:00", laws=BY_LAW)]
    return {"data": {"storting_hearings": rows, "ministry_consultations": sent, "sessions_read": ["2026-2027"]}, "caveats": [], "page": {},
            "provenance": [{"input": "storting_law_cases", "retrieved_at": "2026-12-26"}, {"input": "ministry_consultations", "retrieved_at": None}, {"input": "storting_hearings", "retrieved_at": day}]}


PLACES = {
    "the front page": ("(body, now) => openHearings(body, false, now)", True), "a kommune": ("(body, now) => kommuneHearings(body, null, [], [], {}, now).section", True),
    "a law": ("(body, now) => hearingsAbout(body, 'law', 'law:1', now)", False), "a service": (f"(body, now) => hearingsAbout(body, 'service', '{KINDERGARTEN}', now)", True),
    "a ministry": ("(body, now) => ministry.hearingsPart('Finansdepartementet', [{ id: 'law:1' }], body, now)", True),
    "the case": ("(body, now) => el('div', {}, caseHearings(body.data.storting_hearings, body))", False)}


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
@pytest.mark.parametrize("place", PLACES)
def test_every_list_of_stortingets_hearings_says_the_day_they_were_read(tmp_path: Path, place: str):
    code, ministries = PLACES[place]
    said = view(tmp_path, f"({code})", answer("2026-12-20"), TODAY)
    assert said.count(BOTH if ministries else READ) == 1 and said.count("er lest") == 1 and "26.12.2026" not in said   # each source has its own day; not that of the law cases
    assert ("lagret 25.12.2026" in said) is ministries
    unread = view(tmp_path, f"({code})", answer("2026-12-20", None), TODAY)
    assert unread.count(READ) == 1 and "lagret" not in unread   # the ministries' list was not read
    assert "er lest" not in view(tmp_path, f"({code})", answer(None), TODAY)   # a build made without the day says none


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
def test_a_page_with_only_the_ministries_consultations_says_nothing_of_stortinget(tmp_path: Path):
    body = answer("2026-12-20", [consultation(1, "Endringer i tolloven", "2027-01-08", laws=[{**BY_LAW[0], "document_id": "law:2"}])])
    said = view(tmp_path, "((body, now) => hearingsAbout(body, 'law', 'law:2', now))", body, TODAY)
    assert "tolloven" in said and "lagret 25.12.2026" in said and "Stortinget" not in said


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
def test_the_page_of_all_hearings_and_the_role_page_say_the_day_too(tmp_path: Path):
    parts = "\n;\n".join((ROOT / "site/portal/src" / name).read_text("utf-8") for name in ("core.js", "lists.js", "brief.js", "roles.js", "front.js", "history.js", "storting.js", "hearings.js"))
    api = "const api = async () => { throw"
    for run, words in (("await hearingsView(); said = drawn;", READ), ('const p = rolePage.parts("horingsinstans"); await p.done; said = [p.nodes[1]];', BOTH)):
        (tmp_path / "run.js").write_text(STAND_IN.replace(api, "const api = async path => { if (path === '/hearings') return " + json.dumps(answer("2026-12-20")) + "; throw") + parts + f"""
;(async () => {{ let said, drawn; Date.now = () => {TODAY}; show = (...nodes) => {{ drawn = nodes; }}; visit = foot = () => {{}}; trailBar = caveats = () => null; {run}
  process.stdout.write(JSON.stringify(text(el("div", {{}}, said)))); }})();""", "utf-8")
        done = subprocess.run([NODE, str(tmp_path / "run.js")], capture_output=True, text=True, timeout=60)
        assert done.returncode == 0, done.stderr[-3000:]
        assert json.loads(done.stdout).count(words) == 1 and "lagret 25.12.2026" in done.stdout


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
def test_the_workbench_dates_a_hearing_in_stortinget_by_the_day_it_was_read(tmp_path: Path):
    date = "((h, now, read) => el('p', {}, hearingAnswer.matterOf(h, now, read).facts[0].refs[0].date))"
    storting, ministry = answer(None)["data"]["storting_hearings"][0], consultation(5, "Fra strømmen", None, list_saved=None)
    assert view(tmp_path, date, storting, TODAY, "2026-12-20") == "Lest fra Stortinget 20.12.2026"
    assert "Vi vet ikke hvilken dag" in view(tmp_path, date, storting, TODAY) and "Vi vet ikke hvilken dag" in view(tmp_path, date, ministry, TODAY, "2026-12-20")
    source = (ROOT / "site/portal/src/workbench_hearing.js").read_text("utf-8")
    assert "matterOf(h, now, stortingListed(body))" in source and "m.storting && stortingListed(body) ?" in source   # in the list of sources, and by the deadline at the top


def test_the_list_is_asked_for_only_when_robots_txt_allows_it(tmp_path: Path):
    asked = []
    get = lambda address: asked.append(address) or LIST   # noqa: E731
    for closed in ((403, b""), (200, b"User-agent: *\nDisallow: /no/dokument/hoyringar/\n"), (200, b"<!DOCTYPE html>")):
        with pytest.raises(report.SourceError, match="not asked for"):
            run_fetch_list(tmp_path / "out", get=get, robots=lambda address, closed=closed: closed)
    assert asked == [] and not (tmp_path / "out").exists()
    with pytest.raises(report.SourceError, match="not the list"):
        run_fetch_list(tmp_path / "out", get=lambda address: b"<!DOCTYPE html>", robots=lambda address: OPEN)
    assert not (tmp_path / "out").exists()
    found = run_fetch_list(tmp_path / "out", get=get, robots=lambda address: OPEN)
    assert Path(found["file"]).read_bytes() == LIST and len(asked) == 1 and found["rows"] == 5


def citing(code: str, facts: list[dict], used: str, edited_on: str | None = None) -> dict:
    """A kommune's summary as the build has it, with one decision that rests on the fact ``used``."""
    return {"region_code": code, "written_on": "2026-12-26", "edited_on": edited_on, "generated_by": json.dumps(WROTE["generated_by"]), "changes": "[]", "facts": json.dumps(facts),
            "decisions": json.dumps([{"title": "Hva svarer dere?", "why": {"facts": [used]}, "options": []}])}


def cited(consultations: list[dict], briefs: list[dict]) -> dict[str, dict]:
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    for table, rows in (("storting_hearing", [{"id": "x", "session": "2026-2027", "input_deadline": None, "start": None}]), ("ministry_consultation", consultations), ("kommune_brief", briefs),
                        ("kommune_population", [{"region_code": "4032", "region_name": "Fyresdal"}, {"region_code": "3336", "region_name": "Rollag"}])):
        db.execute(f'CREATE TABLE "{table}" ({", ".join(rows[0])})')
        db.executemany(f'INSERT INTO "{table}" VALUES ({", ".join("?" * len(rows[0]))})', [tuple(r.values()) for r in rows])
    return {c["id"]: c for c in hearings_of(db)["ministry_consultations"]}


def ministry_row(number: int, title: str, **more) -> dict:
    signs = {k: json.dumps(v) if isinstance(v, list) else v for k, v in READER.read(title).items()}
    return {"id": f"c:{number}", "title": title, "summary": None, "published": "2026-11-02", "url": f"https://www.regjeringen.no/no/dokumenter/x/id{number}/", "ministry": "Helse- og omsorgsdepartementet",
            "deadline": "2027-02-02", "status_as_written": "På høring", "list_saved": "2026-12-25", **signs, **more}


def test_a_consultation_a_summary_of_a_kommune_takes_up_may_concern_kommuner_and_says_which_summary():
    """Issue #775: the title of NOU 2026: 12 has no word for kommuner, and the report proposes to merge the small ones."""
    report = {"id": "nou", "from": "source", "title": "NOU 2026: 12 Én helsetjeneste", "url": "https://ys.no/nou.pdf"}
    page = {"id": "side", "from": "source", "title": "Høringen", "url": "https://www.regjeringen.no/no/dokumenter/x/id3/"}
    unused = {"id": "annet", "from": "source", "title": "NOU 2026: 13 Matsystemet", "url": "https://example.org/13"}
    found = cited([ministry_row(1, "Høring - NOU 2026:12 Én helsetjeneste"), ministry_row(2, "Høring – NOU 2026: 13 Matsystemet"), ministry_row(3, "Endringer i sjøloven"), ministry_row(4, "Høring - NOU 2026:1 Noe annet")],
                  [citing("4032", [report, unused], "nou"), citing("3336", [report, page], "side", "2026-12-27")])
    assert [found[f"c:{n}"]["may_concern_kommuner"] for n in (1, 2, 3, 4)] == [True, False, True, False]   # 13 is a source no decision rests on, and 1 is not 12
    assert found["c:1"]["cited_by"] == [{"region_code": "4032", "kommune": "Fyresdal", "written_on": "2026-12-26", "edited_on": None, "generated_by": WROTE["generated_by"]}]
    assert [(c["kommune"], c["edited_on"]) for c in found["c:3"]["cited_by"]] == [("Rollag", "2026-12-27")] and found["c:2"]["cited_by"] == []


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
def test_the_kommune_page_says_that_ai_made_the_link_when_a_summary_is_why_a_hearing_is_there(tmp_path: Path):
    row = {**consultation(1, "Høring - NOU 2026:12 Én helsetjeneste", "2027-02-02"), "may_concern_kommuner": True}
    by = [{"region_code": str(n), "kommune": name, "written_on": "2026-12-26", "generated_by": WROTE["generated_by"]} for n, name in ((3336, "Rollag"), (4032, "Fyresdal"), (5610, "Karasjok"), (301, "Oslo"))]
    body = lambda n: {"data": {"storting_hearings": [], "ministry_consultations": [{**row, "cited_by": by[:n]}], "sessions_read": []}}  # noqa: E731
    two, four = (view(tmp_path, ON_KOMMUNE, body(n), None, {}, TODAY) for n in (2, 4))
    assert "Kan angå kommuner Ikke validert KI har tatt den med i oppsummeringen av Rollag og Fyresdal (Prøvemodell 1, 26.12.2026)." in re.sub(r"\s+", " ", two)
    changed = view(tmp_path, ON_KOMMUNE, {"data": {**body(0)["data"], "ministry_consultations": [{**row, "cited_by": [{**by[0], "edited_on": "2026-12-27"}, by[1]]}]}}, None, {}, TODAY)
    assert "Rollag og Fyresdal (Prøvemodell 1, 26.12.2026, endret av KI 27.12.2026; Prøvemodell 1, 26.12.2026)." in re.sub(r"\s+", " ", changed)   # issue #841: both days
    assert "Rollag, Fyresdal, Karasjok og 1 kommune til" in re.sub(r"\s+", " ", four) and "mange mulige kommuneplikter" not in two
    assert "ut fra ordene i tittelen og omtalen og fra KI-oppsummeringene av kommuner." in two and "KI-oppsummeringene" not in view(tmp_path, ON_KOMMUNE, body(0), None, {}, TODAY)


# --- the order by the nearest deadline still ahead, and the way to the closed ones (issue #1025) ----------------------------------

def oral(number: int, title: str, request: str, input_deadline: str) -> dict:
    return open_hearing(number, title, input_deadline, written=False, request_deadline=request, start="2027-01-12T00:00:00+01:00")


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
def test_an_oral_hearing_stands_by_its_request_deadline_while_that_is_ahead(tmp_path: Path):
    rows = [open_hearing(1, "Endringer i tolloven", "2027-01-05T10:00:00+01:00"), oral(2, "Endringer i straffeloven", "2027-01-04T10:00:00+01:00", "2027-01-08T10:00:00+01:00")]
    body = {"data": {"storting_hearings": rows, "ministry_consultations": None, "sessions_read": ["2026-2027"]}}
    third, fifth = TODAY, 1799103600000   # midnight in Oslo at the start of 3 and of 5 January 2027
    before = view(tmp_path, NOW, body, False, third)
    assert before.index("straffeloven") < before.index("tolloven") and "Be om å delta innen 4.1.2027 kl. 10.00 (i morgen)" in before
    after = view(tmp_path, NOW, {"data": {**body["data"], "storting_hearings": [{**rows[0], "input_deadline": "2027-01-07T10:00:00+01:00"}, rows[1]]}}, False, fifth)
    assert after.index("tolloven") < after.index("straffeloven") and "Be om å delta innen" not in after   # on 8.1 again, after 7.1
    kommune = view(tmp_path, "(function (h, now) { return el('p', {}, dayAndHour(nextDeadline(h, now)) + forAsking(h, now) + '|' + hearingOpen(h, now)); })", rows[1], third)
    assert kommune == "4.1.2027 kl. 10.00 for å be om å delta i en muntlig høring|true"


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
def test_the_closed_hearings_can_all_be_shown_50_at_a_time(tmp_path: Path):
    pressed = """(function (n) { let press = null, focused = null; const create = document.createElement;
      document.createElement = tag => { const node = create(tag); node.focus = () => { focused = node; }; if (tag === 'button') node.addEventListener = (_, f) => { press = f; }; return node; };
      const parts = inSteps([...Array(n).keys()], 50, i => el('li', {}, 'rad ' + (i + 1) + ';')), box = el('div', {}, parts), seen = () => box.querySelectorAll('li').length;
      const button = press && box.querySelectorAll('button')[0], words = () => button ? button.childNodes.map(c => c.text).join('') : '';
      const log = [seen() + ' ' + words()]; while (press && !button.hidden) { press(); log.push(seen() + ' ' + (button.hidden ? 'ferdig' : words())); }
      return el('p', {}, log.join('|') + (focused ? '|fokus ' + focused.childNodes.map(c => c.text).join('') : '')); })"""
    assert view(tmp_path, pressed, 60) == "50 Vis 10 til|60 ferdig|fokus rad 51;"
    assert view(tmp_path, pressed, 120) == "50 Vis 50 til|100 Vis 20 til|120 ferdig|fokus rad 101;"
    assert view(tmp_path, pressed, 50) == "50 "


# Issue #1164: a hearing is tied to a topic by KOSTRA function, with SSB's own list of functions as the key. The labels here are stand-ins.
SSB = {code: f"SSBs navn på {code}" for code in ("201", "221", "232", "243", "253", "258", "261", "265", "275", "283", "302", "340", "345", "350", "353", "244", "251", "252")}
DRAFTS = [json.loads(line) for line in (ROOT / "core/publish/drafts/service_types.jsonl").read_text("utf-8").splitlines() if line.strip()]
FUNCTIONS = {"service_type:" + d["id"].removeprefix("service-type-"): d["kostra_functions"] for d in DRAFTS if d["kind"] == "service_type"}
BY_FUNCTION = Reader(LAWS, [{**s, "kostra_functions": FUNCTIONS[s["id"]] + ["999"]} for s in SERVICES], {"law:2005-06-17-64": DUTY_SECTIONS}, SSB)
TOPICS = {t["id"]: t["functions"].split() for t in csv.DictReader((ROOT / "core/ontology/ogl_ontology/groups/data/topics.csv").open(encoding="utf-8"))}


def test_a_word_for_a_service_carries_the_functions_in_ssbs_list_and_says_when_there_is_none():
    words = {s["word"]: s["kostra_functions"] for s in BY_FUNCTION.read("Pårørende, skjenkebevilling og sykehjem")["service_words"]}
    assert words == {"Pårørende": [{"code": "258", "label": "SSBs navn på 258"}], "skjenkebevilling": [],   # 999 is not in SSB's list, so it is left out
                     "sykehjem": [{"code": "253", "label": "SSBs navn på 253"}, {"code": "261", "label": "SSBs navn på 261"}]}
    assert READER.read("Støtte til pårørende")["service_words"][0]["kostra_functions"] is None   # a build without SSB's list says nothing either way


def test_the_functions_of_the_draft_service_types_tie_each_word_to_one_topic_at_most():
    for service in {s for _, s in SUBJECTS}:
        assert len([t for t, codes in TOPICS.items() if set(codes) & set(FUNCTIONS[service])]) <= 1, service


@pytest.mark.parametrize(("topic", "title"), [
    ("omsorg", "Representantforslag om styrket vern, tydeligere ansvar og én vei inn for pårørende"),
    ("lege-og-forebygging", "Representantforslag om tid og omsorg til barselkvinnene"),
    ("sosial-og-bolig", "Høring av ekspertpanelets rapport om ivaretakelse av barn og unge med rusmiddelproblemer"),
    ("sosial-og-bolig", "Høring – NOU 2026: 16 En mer treffsikker bostøtte"),
    ("integrering", "Representantforslag om å sikre at integrering fører til arbeid, ikke stønadsavhengighet"),
    ("plan-og-byggesak", "Høring – forslag til endringer i plan- og bygningslovgivningen om regulering av korttidsutleie"),
    ("vann-og-avfall", "Representantforslag om at staten må bidra i spleiselaget for å sikre nitrogenrensing av norsk avløpsvann")])
def test_the_open_hearings_of_the_issue_lead_to_their_topic_by_function(topic, title):
    codes = {f["code"] for s in BY_FUNCTION.read(title)["service_words"] for f in s["kostra_functions"]}
    assert [t for t, own in TOPICS.items() if codes & set(own)] == [topic]


def test_a_hearing_on_barneboliger_is_not_on_barnevern_and_on_no_topic():
    """Issue #1259: Dokument 8:68 S (2026–2027) is a case about care services, and no service type of the draft list is a barnebolig."""
    read = BY_FUNCTION.read("Representantforslag om trygge barneboliger")
    assert read["service_words"] == [] and not read["may_concern_kommuner"]
    assert BY_FUNCTION.read("Tiltak i barnevernet")["service_words"][0]["service_type_id"] == "service_type:barnevernstiltak"


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
def test_a_hearing_on_paaroerende_stands_on_omsorg_by_its_function_and_not_on_barnehage(tmp_path: Path):
    title = "Representantforslag om styrket vern, tydeligere ansvar og én vei inn for pårørende"
    body = {"data": {"storting_hearings": [{**open_hearing(1, title, "2027-01-19T23:59:00+01:00"), **BY_FUNCTION.read(title)}], "ministry_consultations": None}}
    shows = "(function (topic, body, now) { return topicPages.parts.lawsOf(topic, body, now); })"

    def page(topic: str) -> str:
        return view(tmp_path, shows, {"laws": [], "service_area_id": None, "functions": TOPICS[topic]}, body, TODAY)
    care = page("omsorg")
    assert "Åpne høringer på området" in care and "pårørende" in care and "KOSTRA-funksjon 258 «SSBs navn på 258» i SSBs liste" in care
    assert "En tjeneste hører til temaet når den har en av temaets KOSTRA-funksjoner (234, 253, 257, 258, 261) i SSBs liste." in care and "Ikke validert" in care
    kindergarten = page("barnehage")
    assert "pårørende" not in kindergarten and "Vi fant ingen åpen høring som nevner lovene eller en tjeneste på området" in kindergarten


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
def test_a_service_without_a_function_in_ssbs_list_says_so_on_the_row(tmp_path: Path):
    signs = "(h => el('div', {}, kommuneSigns(h)))"
    assert "«skjenkebevilling» kan høre til tjenesten service_type:skjenkebevilling (ingen KOSTRA-funksjon i SSBs liste)" in view(tmp_path, signs, BY_FUNCTION.read("Regler for skjenkebevilling"))
    assert "KOSTRA" not in view(tmp_path, signs, READER.read("Regler for skjenkebevilling"))


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own functions")
def test_the_page_says_why_a_consultation_has_no_law_or_regulation_and_how_many_have_none(tmp_path: Path):
    """Issue #1272: an untied consultation still stands in the list, says why in plain words, and the page counts them."""
    reader = Reader(ACTS, [], None)
    sent = [{"id": f"regjeringen:consultation:{n}", "title": title, **reader.read(title, None)} for n, title in enumerate((
        "Høring - forslag til endringer i kringkastingsforskriften", "Høring - forslag til ny postlov", "Høring – NOU 2026: 16 En mer treffsikker bostøtte",
        "Høring – forslag til ny lov om fylkeskommunale tannhelsetjenester mv."))]
    signs = "(function (h) { return el('div', {}, kommuneSigns(h)); })"
    tied, report = view(tmp_path, signs, sent[0]), view(tmp_path, signs, sent[2])
    assert "Forskrifter teksten nevner: kringkastingsforskriften." in tied and "hvis forskriften endres" in tied and "Ikke koblet" not in tied
    assert "Ikke koblet til en lov eller forskrift: høringen gjelder en utredning, rapport, strategi eller plan. Ikke validert" in report
    counted = view(tmp_path, "(function (sent) { return untiedCount(sent); })", sent)
    assert counted.startswith("3 av 4 høringer fra departementene er ikke koblet til en lov eller forskrift, men står likevel i listene.")
    assert "2: høringen gjelder en ny lov eller forskrift; 1: høringen gjelder en utredning" in counted and counted.endswith("Ikke validert")
