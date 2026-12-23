"""What a section said before it changed, carried over from the live site (issue #466, part 1). The law is hand-made; no network."""

from __future__ import annotations

import hashlib
import io
import json
import sqlite3
import tarfile
import urllib.error
from pathlib import Path

import pytest

from ogl_publish import sectionhistory
from ogl_publish.__main__ import main
from ogl_publish.export import export
from ogl_publish.sectionhistory import CHECKSUM, FILE, FLAG, NotThere, Unreadable, advance, fetcher, files
from ogl_publish.store import load

from test_publish import LAW, S1, make_build

DOC, OTHER, REG = "law:2001-01-01-1", "law:2002-02-02-2", "forskrift:2003-03-03-3"
S, S2, S3 = (f"section:2001-01-01-1:paragraf-{n}" for n in (1, 2, 3))


class Night:
    """One night's build: the law as it stands, and the file of each document in the pack."""

    def __init__(self, day: str, sections: dict[str, dict[str, str]], raw: dict[str, str] | None = None) -> None:
        self.day, self.sections = day, sections
        self.raw = raw or {f"{d}.xml": json.dumps(s) for d, s in sections.items()}
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.execute('CREATE TABLE "document" (id, kind, source_path, in_force_as_of)')
        self.db.execute('CREATE TABLE "section" (id, document_id, ordinal, title, text)')
        for d, of in sections.items():
            self.db.execute('INSERT INTO "document" VALUES (?, ?, ?, ?)', (d, d.split(":")[0], f"{d}.xml", day))
            self.db.executemany('INSERT INTO "section" VALUES (?, ?, ?, ?, ?)', [(k, d, n, "Tittel", t) for n, (k, t) in enumerate(of.items())])

    def history(self, live: "Live | None", reader: str = "r1", **more) -> dict:
        return advance(self.db, self.raw, reader, live, **more)[0]

    def publish(self, history: dict | None) -> "Live":
        site = {"data/build.json": {"build": {"id": "b" + self.day}, FLAG: history is not None}}
        site |= {f"data/doc/{d.replace(':', '-')}.json": {"build": "b" + self.day, "sections": [{"id": k, "title": "Tittel", "text": t} for k, t in of.items()]}
                 for d, of in self.sections.items()}
        site |= files(history) if history else {}
        if history:
            site["data/build.json"][CHECKSUM] = hashlib.sha256(json.dumps(history).encode()).hexdigest()
        return Live(site)


class Live:
    """The site that is live, read the way ``fetcher`` reads it."""

    def __init__(self, site: dict) -> None:
        self.site, self.asked = {k: json.dumps(v).encode() for k, v in site.items()}, []

    def __call__(self, relative: str) -> bytes:
        self.asked.append(relative)
        if relative not in self.site:
            raise NotThere(relative)
        if self.site[relative] is None:
            raise Unreadable(relative)
        return self.site[relative]


def one(day: str, text: str = "Kommunen skal prøve leker.", **more: str) -> Night:
    return Night(day, {DOC: {S: text, S2: "Prøving er gratis.", **more}, OTHER: {"section:2002-02-02-2:paragraf-1": "Alle skal dele."}})


# --- one night to the next ----------------------------------------------------------------------------------------------

def test_the_first_night_begins_empty_and_asks_for_no_law_text():
    live = one("2026-12-22").publish(None)   # the site as it is before this change: a build, and no history
    night = one("2026-12-23", "Kommunen kan prøve leker.")
    history, began = advance(night.db, night.raw, "r1", live)
    assert began is True
    assert (history["since"], history["days"], history["versions"]) == ("2026-12-23", [], {}) and live.asked == ["data/build.json"]
    assert "begins empty" in sectionhistory.summary(history, began)
    quiet = one("2026-12-24", "Kommunen kan prøve leker.")   # the next night nothing has changed: it does not begin again
    history, began = advance(quiet.db, quiet.raw, "r1", night.publish(history))
    assert began is False and "0 earlier wordings kept" in sectionhistory.summary(history, began)


def test_an_old_copy_of_the_history_stops_the_build():
    first = one("2026-12-22")
    old = first.publish(first.history(None))
    second = one("2026-12-23", "Kommunen kan prøve leker.")
    live = second.publish(second.history(old))
    live.site[FILE] = old.site[FILE]   # a cache still gives last night's file
    with pytest.raises(Unreadable, match="an old copy"):
        one("2026-12-24", "Kommunen kan prøve leker.").history(live)


def test_an_earlier_text_survives_two_builds_in_a_row():
    first = one("2026-12-22")
    live = first.publish(first.history(None))
    second = one("2026-12-23", "Kommunen kan prøve leker.")
    live = second.publish(second.history(live))
    third = one("2026-12-24", "Kommunen kan prøve leker.")   # nothing changed this night
    live = third.publish(third.history(live))
    fourth = one("2026-12-25", "Kommunen må prøve leker.")
    history = fourth.history(live)
    kept = history["versions"][DOC][S]
    assert [v["text"] for v in kept] == ["Kommunen kan prøve leker.", "Kommunen skal prøve leker."]
    assert [(v["seen_first"], v["seen_last"], v["seen_replaced_on"]) for v in kept] == [("2026-12-23", "2026-12-24", "2026-12-25"), ("2026-12-22", "2026-12-22", "2026-12-23")]
    assert [d["day"] for d in history["days"]] == ["2026-12-25", "2026-12-23"] and history["days"][0]["changed"] == {DOC: [S]}
    assert history["since"] == "2026-12-22" and not any(v["our_reader_changed"] or v["section_gone"] for v in kept)


def test_only_the_documents_that_differ_are_read_from_the_live_site():
    first = one("2026-12-22")
    live = first.publish(first.history(None))
    one("2026-12-23", "Kommunen kan prøve leker.").history(live)
    assert live.asked == ["data/build.json", FILE, "data/doc/law-2001-01-01-1.json"]


def test_a_section_and_a_document_that_come_and_go():
    first = Night("2026-12-22", {DOC: {S: "Én.", S2: "To."}, OTHER: {"x": "Alle."}})
    live = first.publish(first.history(None))
    second = Night("2026-12-23", {DOC: {S: "Én.", S3: "Tre."}, REG: {"y": "Ny."}})
    history = second.history(live)
    (day,) = history["days"]
    assert (day["changed"], day["new"], day["gone"]) == ({}, {DOC: [S3]}, {DOC: [S2]})
    assert (day["new_documents"], day["gone_documents"]) == ([REG], [OTHER])
    assert history["versions"][DOC][S2][0]["section_gone"] is True and OTHER not in history["versions"]
    third = Night("2026-12-24", {DOC: {S: "Én.", S3: "Tre på nytt."}, REG: {"y": "Ny."}})
    assert third.history(second.publish(history))["versions"][DOC][S3][0]["seen_first"] == "2026-12-23"   # the day it came


def test_a_change_in_our_reader_is_not_a_change_in_the_law():
    first = one("2026-12-22")
    live = first.publish(first.history(None))
    second = one("2026-12-23", "Kommunen skal prøve leker. Kommunen skal prøve leker.")
    second.raw = first.raw   # Lovdata's file is the same
    history = second.history(live, reader="r2")
    assert history["versions"] == {} and history["days"] == []
    third = one("2026-12-24", "Kommunen kan prøve leker.")   # both changed the same night
    (kept,) = third.history(second.publish(history), reader="r3")["versions"][DOC][S]
    assert kept["our_reader_changed"] is True


def test_spaces_and_a_second_build_the_same_day_change_nothing():
    first = one("2026-12-22")
    history = first.history(None)
    again = one("2026-12-22", "Kommunen  skal\nprøve leker.").history(first.publish(history))
    assert again["versions"] == {} and again["days"] == []


# --- the live site cannot be read ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("breaks", [
    lambda site: site.update({FILE: None}), lambda site: site.pop(FILE), lambda site: site.update({FILE: b"<html>"}), lambda site: site.update({FILE: b"{}"}),
    lambda site: site.update({FILE: b'{"format": 99}'}), lambda site: site.update({"data/build.json": None}), lambda site: site.pop("data/build.json"),
    lambda site: site.update({"data/build.json": b"[]"}), lambda site: site.pop("data/doc/law-2001-01-01-1.json"),
    lambda site: site.update({"data/doc/law-2001-01-01-1.json": b'{"build": "another", "sections": []}'}),
])
def test_a_live_file_that_cannot_be_read_never_gives_an_empty_history(breaks):
    first = one("2026-12-22")
    live = first.publish(first.history(None))
    breaks(live.site)
    with pytest.raises(Unreadable):
        one("2026-12-23", "Kommunen kan prøve leker.").history(live)


def test_a_new_site_begins_empty_and_the_same_switch_does_not_wipe_a_site_that_has_a_history():
    first = one("2026-12-22")
    assert first.history(Live({}), new_site=True)["versions"] == {}
    second = one("2026-12-23", "Kommunen kan prøve leker.")
    live = first.publish(first.history(None))
    assert second.history(live, new_site=True)["versions"][DOC][S]
    live.site["index.html"] = b"<html>"
    del live.site["data/build.json"]   # one wrong 404
    with pytest.raises(Unreadable):
        second.history(live, new_site=True)


def test_the_fetcher_tries_again_and_says_why_it_gave_up():
    calls = []

    def opener(answers):
        def open_(request, timeout):
            calls.append(request.full_url)
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return io.BytesIO(answer)
        return open_

    def http(code):
        return urllib.error.HTTPError("https://x", code, "", {}, None)

    assert fetcher("https://x/", (0, 0), opener([TimeoutError("timed out"), http(503), b"{}"]))("data/a.json") == b"{}"
    assert calls == ["https://x/data/a.json"] * 3
    assert fetcher("https://x", (0, 0), opener([b"<html>try later</html>", b"{}"]))("data/a.json") == b"{}"
    with pytest.raises(Unreadable, match="data/a.json could not be read from the live site after 3 tries: HTTP 502"):
        fetcher("https://x", (0, 0), opener([http(500), http(502), http(502)]))("data/a.json")
    with pytest.raises(NotThere):
        fetcher("https://x", (0, 0), opener([http(404)]))("data/a.json")


# --- the command and the folder --------------------------------------------------------------------------------------------

def test_the_command_and_the_export_carry_a_wording_over_two_builds(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(Path(__file__).parents[1])
    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    database.chmod(0o644)   # a loaded build is read-only; here it stands for one night's build after another
    paths = [r[0] for r in sqlite3.connect(database).execute('SELECT source_path FROM "document"')]
    if None in paths:   # the hand-made graph names no file: give each document one
        with sqlite3.connect(database) as db:
            db.execute("UPDATE document SET source_path = replace(id, ':', '-') || '.xml', in_force_as_of = COALESCE(in_force_as_of, '2026-12-22')")
            paths = [r[0] for r in db.execute('SELECT source_path FROM "document"')]

    def pack(name: str, words: str) -> Path:
        with tarfile.open(tmp_path / name, "w:bz2") as archive:
            for path in paths:
                info = tarfile.TarInfo(path)
                info.size = len(words)
                archive.addfile(info, io.BytesIO(words.encode()))
        return tmp_path / name

    served: list[Path] = []
    monkeypatch.setattr(sectionhistory, "fetcher", lambda address: lambda relative: (served[-1] / relative).read_bytes())

    def night(number: int) -> Path:
        out, packed = tmp_path / f"h{number}.json", str(pack(f"p{number}.tar.bz2", f"night {number}"))
        assert main(["history", str(database), "--laws", packed, "--forskrifter", packed, "--live", "https://x" if served else "", "--out", str(out)]) == 0
        export(database, tmp_path / f"dist{number}", section_history=out)
        served.append(tmp_path / f"dist{number}")
        return served[-1]

    old = sqlite3.connect(database).execute("SELECT text FROM section WHERE id = ?", (S1,)).fetchone()[0]
    night(1)
    assert "begins empty" in capsys.readouterr().out
    with sqlite3.connect(database) as db:
        db.execute("UPDATE section SET text = 'Nå står det noe annet.' WHERE id = ?", (S1,))
    night(2)
    last = night(3)
    assert "1 earlier wordings kept" in capsys.readouterr().out
    page = json.loads((last / "data" / "section_versions" / f"{LAW.replace(':', '-')}.json").read_text("utf-8"))
    assert [v["text"] for v in page["sections"][S1]] == [old]
    assert json.loads((last / "data" / "section_versions.json").read_text("utf-8"))["days"][0]["changed"] == {LAW: [S1]}
    assert json.loads((last / "data" / "build.json").read_text("utf-8"))[FLAG] is True

    def down(relative):
        raise Unreadable(f"{relative}: HTTP 503")
    monkeypatch.setattr(sectionhistory, "fetcher", lambda address: down)
    packed = str(tmp_path / "p3.tar.bz2")
    assert main(["history", str(database), "--laws", packed, "--forskrifter", packed, "--live", "https://x", "--out", str(tmp_path / "none.json")]) == 1
    error = capsys.readouterr().err
    assert error.count("\n") == 1 and "HTTP 503" in error and not (tmp_path / "none.json").exists()


def test_an_export_without_a_history_says_so(tmp_path: Path):
    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    assert json.loads((tmp_path / "dist" / "data" / "build.json").read_text("utf-8"))[FLAG] is False
    assert not (tmp_path / "dist" / FILE).exists()


def test_the_build_script_keeps_the_history_before_it_writes_the_folder():
    script = (Path(__file__).parents[1] / "scripts" / "netlify_build.sh").read_text("utf-8")
    assert script.index("check_against_live.py") < script.index("ogl_publish history") < script.index("ogl_publish export")
    assert '--section-history "$WORK/section_history.json"' in script
