"""The reader of the ministries' circulars at regjeringen.no: what it may ask for, when it stops, and what it keeps. No network."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from regjeringen import __main__ as entry
from regjeringen import circulars
from regjeringen.circulars import BASE, LIST, Answer, Site, Stop

ROBOTS = "User-agent: *\nDisallow: /Utilities/\nDisallow: /*/?documenttype\n"
FOLDER, OTHER = "a" * 32, "b" * 32
ROWS = [("id3000001", "Rundskriv H-1/26 Om budsjett", "02.12.2026"), ("id3000002", "Rundskriv A-2/26 Om satser", "01.12.2026")]


def address(key: str) -> str:
    return f"{BASE}/no/dokumenter/et-rundskriv/{key}/"


def list_page(rows=ROWS, total: int | None = None) -> bytes:
    items = "".join(f'<li class="listItem"><h2 class="title"> <a href="/no/dokumenter/et-rundskriv/{key}/?utm=1">{title}</a></h2><span class="date">{day}</span>'
                    f'<span class="type">Rundskriv</span><span class="department">Et departement</span></li>' for key, title, day in rows)
    return f"<p>Viser 1-20 av {len(rows) if total is None else total} treff.</p><ul>{items}</ul>".encode()


def document(title: str, links: str = f'<a href="/contentassets/{FOLDER}/no/pdfs/h-1.pdf">Last ned</a>', text: str = "Kommunen skal betale.") -> bytes:
    return f'<meta name="DC.Title" content="{title}"><meta name="DC.Date" content="2026-12-02"><meta name="DC.Creator" content="Et departement"><p>{text}</p>{links}'.encode()


class Web:
    """A stand-in for the site: an address and its answer. An address nobody put there answers 404."""

    def __init__(self, robots: str | Answer = ROBOTS, **more):
        self.answers = {circulars.feed.ROBOTS: robots if isinstance(robots, Answer) else Answer(200, robots.encode()), LIST: Answer(200, list_page()),
                        **{address(key): Answer(200, document(title)) for key, title, _ in ROWS}, f"{BASE}/contentassets/{FOLDER}/no/pdfs/h-1.pdf": Answer(200, b"%PDF-1")}
        self.asked: list[str] = []
        self.slept: list[float] = []

    def __call__(self, where: str) -> Answer:
        self.asked.append(where)
        return self.answers.get(where, Answer(404, b""))

    def site(self) -> Site:
        return Site(self, self.slept.append)


def run(web: Web, out: Path, **more):
    return circulars.run(out, web.site(), "2026-12-25", lambda text: "Kari Testesen" in text, **more)


@pytest.mark.parametrize("robots", [
    Answer(403, b"Just a moment"), Answer(404, b""), Answer(200, b"<html>a page</html>"), "",
    "User-agent: *\nUser-agent: Otherbot\nDisallow: /no/dokument/",          # a name after the star is the same group
    "User-agent: *\nDisallow: /admin/\n\nUser-agent: ClaudeBot\nDisallow: /",   # AI agents by name
    "User-agent: *\nDisallow:\n\nUser-agent: OpenGovernanceLab\nDisallow: /no/",
])
def test_robots_txt_that_is_not_given_or_closes_the_list_ends_the_run_after_one_request(robots):
    web = Web(robots)
    with pytest.raises(Stop):
        web.site()
    assert web.asked == [circulars.feed.ROBOTS]


def test_the_pause_is_three_seconds_or_what_robots_txt_asks_for():
    assert Web().site().pause == 3.0
    assert Web("User-agent: *\nCrawl-delay: 10\nDisallow: /x\n").site().pause == 10.0
    assert Web("User-agent: Otherbot\nCrawl-delay: 90\n\nUser-agent: *\nCrawl-delay: 1\nDisallow: /x\n").site().pause == 3.0


def test_a_run_reads_the_list_and_each_document_once_and_then_only_what_changed(tmp_path: Path):
    web = Web()
    first = run(web, tmp_path)
    assert first["ok"] and first["read"] == 2 and web.slept == [3.0] * (len(web.asked) - 1)
    (one, _) = [json.loads(line) for line in (tmp_path / "circulars.jsonl").read_text("utf-8").splitlines()]
    assert (one["number"], one["date"], one["ministry"], one["files"][0]["file"], one["look_at"]) == ("H-1/26", "2026-12-02", "Et departement", "1-h-1.pdf", [])
    assert (tmp_path / "documents" / "id3000001" / "1-h-1.pdf").read_bytes() == b"%PDF-1"
    web.asked.clear()
    assert run(web, tmp_path)["read"] == 0 and web.asked == [circulars.feed.ROBOTS, LIST]
    web.answers[LIST] = Answer(200, list_page([ROWS[0], ("id3000002", "Rundskriv A-2/26 Om nye satser", "01.12.2026")]))
    again = run(web, tmp_path)
    assert again["ids"] == ["id3000002"] and again["to_look_at"] == {"id3000002": ["the page's title is not the list's"]}


@pytest.mark.parametrize("answer", [Answer(403, b""), Answer(429, b""), Answer(503, b""), Answer(200, b"<title>Just a moment...</title>"), Answer(200, b"error code: 1010"),
                                    Answer(302, b"", "https://example.no/"), Answer(301, b"", "/no/dokumenter/et-annet/id9999999/"), Answer(302, b"", "/Utilities/Login")])
def test_the_first_refusal_ends_the_run_and_what_was_read_is_kept(tmp_path: Path, answer: Answer):
    web = Web()
    web.answers[address("id3000002")] = answer
    ended = run(web, tmp_path)
    assert not ended["ok"] and ended["ids"] == ["id3000001"] and ended["left_for_the_next_run"] == 1
    assert web.asked[-1] == address("id3000002") and web.asked.count(address("id3000002")) == 1   # never asked again, and the redirect is not followed


def test_a_redirect_to_the_same_document_is_followed_only_when_robots_txt_allows_it(tmp_path: Path):
    web = Web()
    web.answers[address("id3000001")] = Answer(301, b"", "/no/dokumenter/nytt-navn/id3000001/")
    web.answers[f"{BASE}/no/dokumenter/nytt-navn/id3000001/"] = Answer(200, document(ROWS[0][1]))
    assert run(web, tmp_path / "a", only=["id3000001"])["ok"]
    web.answers[circulars.feed.ROBOTS] = Answer(200, (ROBOTS + "Disallow: /no/dokumenter/nytt-navn\n").encode())
    ended = run(web, tmp_path / "b", only=["id3000001"])
    assert "robots.txt closes" in ended["stopped"] and web.asked[-1] == address("id3000001")


def test_files_cited_from_another_document_are_not_fetched_and_a_person_is_told(tmp_path: Path):
    web = Web()
    web.answers[address("id3000001")] = Answer(200, document(ROWS[0][1], f'<a href="/contentassets/{FOLDER}/h-1.pdf">Last ned</a><a href="/contentassets/{OTHER}/annet.pdf">Se</a>', "Skrevet til Kari Testesen."))
    found = run(web, tmp_path, only=["id3000001"])
    assert found["to_look_at"]["id3000001"] == ["files were not fetched: another document's, or more than the reader takes", "the text may name a private person"]
    assert not any("contentassets" in a for a in web.asked)


def test_a_list_that_is_cut_short_replaces_nothing(tmp_path: Path):
    web = Web()
    run(web, tmp_path)
    kept = (tmp_path / "circulars_list.jsonl").read_text("utf-8")
    for page in (list_page(ROWS[:1], total=2), list_page(ROWS[:1])):   # fewer rows than it states, and far fewer than last time
        web.answers[LIST] = Answer(200, page)
        with pytest.raises(Stop):
            run(web, tmp_path)
    assert (tmp_path / "circulars_list.jsonl").read_text("utf-8") == kept


def test_an_id_is_id_and_digits_and_no_other_address_is_asked_for(tmp_path: Path):
    for wrong in ("3198347", "id", "id12/../../x", "../id3198347", "id3198347/"):
        with pytest.raises(ValueError):
            circulars.checked_id(wrong)
    for wrong in ("https://example.no/no/dokumenter/x/id3000001/", f"{BASE}/no/rss/Rss/2581966/", f"{LIST}?documenttype=x", f"{BASE}/contentassets/{FOLDER}/x.exe", "http" + LIST[5:]):
        assert circulars.kind_of(wrong) is None
    with pytest.raises(SystemExit):
        entry.main(["circulars", "--out", str(tmp_path), "--id", "id1/../x"])


def test_the_folder_with_most_files_is_the_documents_own():
    page = "".join(f'<a href="/contentassets/{folder}/{name}">x</a>' for folder, name in ((FOLDER, "vedlegg-1.xlsx"), (OTHER, "prop.pdf"), (FOLDER, "vedlegg-2.xlsx")))
    own, others = circulars.own_files(page)
    assert [f.rsplit("/", 1)[-1] for f in own] == ["vedlegg-1.xlsx", "vedlegg-2.xlsx"] and [f.rsplit("/", 1)[-1] for f in others] == ["prop.pdf"]


@pytest.mark.parametrize("most", [0, -1])
def test_a_run_reads_at_least_one_document_so_a_number_below_one_is_refused_before_anything_is_written(tmp_path: Path, most: int):
    with pytest.raises(ValueError):
        run(Web(), tmp_path, most=most)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("gone", [b'<meta name="DC.Title" content="Rundskriv H-1/26 Om budsjett">', b'<meta name="DC.Date" content="2026-12-02">'])
def test_a_document_page_with_another_layout_ends_the_run_and_its_files_are_not_asked_for(tmp_path: Path, gone: bytes):
    web = Web()
    first = address(ROWS[0][0])
    web.answers[first] = Answer(200, web.answers[first].body.replace(gone, b""))
    result = run(web, tmp_path)
    assert not result["ok"] and "layout" in result["stopped"] and result["read"] == 0
    assert web.asked[-1] == first


def test_no_more_than_the_first_files_of_a_document_are_fetched_and_the_rest_are_listed():
    links = "".join(f'<a href="/contentassets/{FOLDER}/{n}.pdf">v</a>' for n in range(circulars.MOST_FILES + 2))
    own, rest = circulars.own_files(links)
    assert len(own) == circulars.MOST_FILES and [r.rsplit("/", 1)[1] for r in rest] == ["20.pdf", "21.pdf"]
