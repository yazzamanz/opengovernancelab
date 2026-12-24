"""Hearings and consultations a reader can answer: the two readers, the project's own reading, and the page (issues #121, #162)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from ogl_publish.steps.hearings import DUTY_SECTIONS, SUBJECTS, Reader
from regjeringen import feed, report
from regjeringen.__main__ import main as regjeringen_main
from regjeringen.__main__ import run_feed
from stortinget.__main__ import run_hearing_list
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
    assert "Frist for skriftlig innspill 8.1.2027 kl. 10.00" in shown and "muntlig høring 12.1.2027, be om å delta innen 4.1.2027 kl. 10.00" in shown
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
