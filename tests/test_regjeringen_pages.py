"""The reader of consultation pages. No network. Every name in the made-up pages is invented."""

from __future__ import annotations

import json

import pytest

from regjeringen import pages, report
from regjeringen.__main__ import PageFetcher, run_pages

BASE = "https://www.regjeringen.no/no/dokumenter/horing-om-noe/id{}/"
SENDERS = ["Oppdiktet Forening", "Kari Oppdiktet Nordmann", "Tullekommune", "Ola Oppdiktet Hansen"]
RESPONSE_TEXT = "Vi mener forslaget er uheldig av oppdiktede grunner."


def page(reference="24/4515", result=True, with_list=True, layout=True):
    head = ('<meta name="DC.Title" content="Høring om noe"><meta name="DC.Creator" content="Justis- og beredskapsdepartementet">'
            '<meta name="DC.Date" content="2024-07-05"><meta name="DC.Subject" content="Lov og rett"><meta name="DC.Subject" content="EØS">')
    result_box = ('<div class="factbox-content"><div id="horingsresultat"></div><ul><li>'
                  '<a href="https://lovdata.no/dokument/LTI/forskrift/2025-02-24-365">Forskrift om endring</a></li><li>'
                  '<a href="/no/dokumenter/prop.-42-l-20252026/id3150000/">Prop. 42 L (2025–2026)</a></li></ul></div>') if result else ""
    answers = ('<div class="factbox-content"><div id="horingssvar"></div><ul><li>'
               '<a href="/no/dokumenter/horing-om-noe/id1/?showSvar=true&consterm=&page=1&isFilterOpen=true">Se svarene</a></li></ul></div>') if with_list else ""
    body = (f'<div class="horing-meta content-row"><span>Status: Ferdigbehandla</span> <span>Høyringsfrist: 06.09.2024</span></div>'
            f'{result_box}<div class="factbox-content"><div id="horingsbrev"></div><p class="horing-ref">Vår ref.: {reference}</p>'
            f'<p>Departementet sender med dette på høring …</p></div>'
            f'<div class="factbox-content"><div id="horingsnotater"></div><p><a href="/contentassets/abc/hoyringsnotat.pdf">Høyringsnotat</a></p></div>'
            f'<div class="factbox-content"><div id="horingsinstanser"></div><p>{SENDERS[0]}</p><p>{SENDERS[2]}</p><p>Enda en</p></div>{answers}')
    return f'<html><head>{head}</head><body class="{"page-horing" if layout else "page-article"}">{body}</body></html>'


def answers(rows, total, sentence="Viser 1-{n} av {t} treff."):
    items = "".join(f"<li id='{sender.replace(' ', '_')}' data-instans='{category}'><a href='?uid=11111111-2222' rel='nofollow'>{sender}</a></li>"
                    for sender, category in rows)
    return (f'<html><body class="page-horing"><div class="results"><p class="count">{sentence.format(n=len(rows), t=total)}</p>'
            f'<ul class="link-list" data-horingssvar-list>{items}</ul><p>{RESPONSE_TEXT}</p></div></body></html>')


LIST = answers([(SENDERS[0], "Bruker- og interesseorganisasjon"), (SENDERS[1], "Privatperson"), (SENDERS[2], "Kommune"),
                (SENDERS[3], "Privatperson"), ("Uten kategori AS", "")], 5, "Søket ditt ga {t} treff.")


class Site:
    def __init__(self, answers_by_address):
        self.answers, self.asked, self.slept = answers_by_address, [], []

    def http(self, address):
        self.asked.append(address)
        answer = self.answers[address]
        if isinstance(answer, list):
            answer = answer.pop(0) if len(answer) > 1 else answer[0]
        return answer if isinstance(answer, tuple) else (200, answer, None)

    def fetcher(self, cache):
        return PageFetcher(cache, pause=3.0, http=self.http, sleep=self.slept.append)


def index(tmp_path, ids=(1,)):
    tmp_path.mkdir(parents=True, exist_ok=True)
    path = tmp_path / "consultations.jsonl"
    path.write_text("".join(json.dumps({"id": f"regjeringen:consultation:{i}", "page_id": str(i), "url": BASE.format(i),
                                        "year_sent": 2024, "sent": f"2024-07-0{i}"}) + "\n" for i in ids))
    return path


def run(tmp_path, site, ids=(1,), **more):
    manifest = run_pages(tmp_path / "out", index(tmp_path, ids), tmp_path / "cache", fetcher=site.fetcher(tmp_path / "cache"),
                         retrieved_at="2026-12-19T00:00:00Z", **more)
    records = [json.loads(line) for line in (tmp_path / "out" / "consultation_pages.jsonl").read_text().splitlines()]
    return manifest, records


def test_only_the_page_and_its_list_of_responses_may_be_requested():
    ok = BASE.format(7)
    assert pages.allowed(ok) == ok and pages.list_address(ok) == ok + "?showSvar=true"
    assert pages.list_address(ok, 3) == ok + "?showSvar=true&page=3"
    for refused in (ok + "?uid=98e0aa4b-ad6e", ok + "?showSvar=true&consterm=&page=1&isFilterOpen=true", ok + "?topic=x",
                    "https://www.regjeringen.no/api/x/id7/", ok + "?showSvar=true&uid=1", "https://example.org/no/id7/",
                    ok + "?showSvar=true&page=0", "https://www.regjeringen.no/no/dokumenter/id7/?term=a", "https://www.regjeringen.no/no/tema/x/id7/"):
        with pytest.raises(pages.NotAllowed):
            pages.allowed(refused)


def test_a_page_gives_its_case_reference_with_the_ministry_its_links_and_counts(tmp_path):
    site = Site({BASE.format(1): page(), BASE.format(1) + "?showSvar=true": LIST})
    manifest, (record,) = run(tmp_path, site)
    assert record["id"] == "regjeringen:consultation:1" and record["ministry_on_the_page"] == "Justis- og beredskapsdepartementet"
    assert record["ministry_case"] == {"ministry": "Justis- og beredskapsdepartementet", "number": "24/4515"}  # never the number alone
    assert record["case_reference_as_written"] == "Vår ref.: 24/4515" and record["subjects"] == ["Lov og rett", "EØS"]
    assert record["status_box_as_written"] == "Status: Ferdigbehandla Høyringsfrist: 06.09.2024"
    assert [l["href"] for l in record["result_links"]] == ["https://lovdata.no/dokument/LTI/forskrift/2025-02-24-365",
                                                           "https://www.regjeringen.no/no/dokumenter/prop.-42-l-20252026/id3150000/"]
    assert [l["href"] for l in record["paper_links"]] == ["https://www.regjeringen.no/contentassets/abc/hoyringsnotat.pdf"]
    assert record["invited_lines"] == 3 and record["sections"] == list(pages.SECTIONS)
    assert manifest["ok"] and manifest["pages_read"] == 1 and manifest["with_result_links"] == 1 and manifest["result_links"] == 2


def test_responses_are_counted_per_sender_category_in_the_sources_own_words(tmp_path):
    site = Site({BASE.format(1): page(), BASE.format(1) + "?showSvar=true": LIST})
    manifest, (record,) = run(tmp_path, site)
    assert record["responses"] == {"responses_counted": 5, "responses_stated_by_the_page": 5, "counted_equals_stated": True,
                                   "responses_by_sender_category": {"Bruker- og interesseorganisasjon": 1, "Kommune": 1,
                                                                    "Privatperson": 2, "no_category_given": 1},
                                   "list_pages_read": 1}
    assert manifest["responses_counted"] == 5 and "not of organisations" in manifest["sender_categories_are"]


def test_no_name_of_a_sender_and_no_text_of_a_response_is_anywhere_in_the_output(tmp_path, capsys):
    site = Site({BASE.format(1): page(), BASE.format(1) + "?showSvar=true": LIST})
    manifest, _ = run(tmp_path, site)
    written = "".join(path.read_text() for path in (tmp_path / "out").iterdir())
    for secret in (*SENDERS, "Uten kategori AS", RESPONSE_TEXT, "Oppdiktet", "uid=", "11111111-2222", "Enda en"):
        assert secret not in written, secret
    captured = capsys.readouterr()
    assert "Oppdiktet" not in captured.out + captured.err
    assert "No name of a sender" in manifest["not_kept"]


def test_a_long_list_is_read_page_by_page_until_the_stated_total(tmp_path):
    address = BASE.format(1)
    first = answers([(f"Avsender {n}", "Kommune") for n in range(100)], 130)
    second = answers([(f"Avsender {n}", "Annen") for n in range(30)], 130, "Viser 101-{n} av {t} treff.")
    site = Site({address: page(), address + "?showSvar=true": first, address + "?showSvar=true&page=2": second})
    manifest, (record,) = run(tmp_path, site)
    assert site.asked == [address, address + "?showSvar=true", address + "?showSvar=true&page=2"]
    assert record["responses"]["responses_counted"] == 130 and record["responses"]["list_pages_read"] == 2
    assert record["responses"]["responses_by_sender_category"] == {"Annen": 30, "Kommune": 100}
    assert manifest["addresses_requested"] == site.asked and manifest["requests"] == 3


def test_a_count_that_differs_from_what_the_page_states_is_listed(tmp_path):
    address = BASE.format(1)
    site = Site({address: page(), address + "?showSvar=true": answers([("A", "Kommune")], 4, "Søket ditt ga {t} treff."),
                 address + "?showSvar=true&page=2": answers([], 4, "Søket ditt ga {t} treff.")})
    manifest, (record,) = run(tmp_path, site)
    assert record["responses"]["counted_equals_stated"] is False
    assert manifest["pages_where_counted_differs_from_stated"] == ["regjeringen:consultation:1"]


def test_requests_come_one_at_a_time_with_a_pause_and_a_rerun_asks_for_nothing(tmp_path):
    answers_by_address = {BASE.format(i): page(with_list=False) for i in (1, 2, 3)}
    site = Site(answers_by_address)
    manifest, records = run(tmp_path, site, ids=(1, 2, 3))
    assert len(site.asked) == 3 and site.slept == [3.0, 3.0] and manifest["pause_seconds"] == 3.0 and len(records) == 3
    again = Site(answers_by_address)
    manifest, records = run(tmp_path, again, ids=(1, 2, 3))
    assert again.asked == [] and manifest["requests"] == 0 and manifest["answers_from_cache"] == 3 and len(records) == 3


def test_429_makes_the_reader_wait_and_try_again(tmp_path):
    address = BASE.format(1)
    site = Site({address: [(429, "", "20"), (429, "", None), page(with_list=False)]})
    manifest, records = run(tmp_path, site)
    assert len(site.asked) == 3 and manifest["back_offs_on_429"] == 2 and len(records) == 1
    assert site.slept == [20.0, 3.0, 24.0, 3.0]  # Retry-After, then the pause, then a longer wait, then the pause


def test_a_challenge_page_stops_the_run_and_is_not_read_as_a_consultation(tmp_path):
    challenge = "<html><head><title>Just a moment...</title></head><body class='page-horing'><div class='horing-meta'>x</div></body></html>"
    site = Site({BASE.format(2): page(with_list=False), BASE.format(1): (403, challenge, None), BASE.format(3): page(with_list=False)})
    manifest, records = run(tmp_path, site, ids=(1, 2, 3))  # read newest first: 3, then 2, then 1
    assert [r["page_id"] for r in records] == ["3", "2"] and manifest["failures"] == ["stopped_at_a_challenge_page"]
    assert "not the document" in manifest["stopped"] and not manifest["ok"]
    assert not any(path.read_text().startswith("<html><head><title>Just") for path in (tmp_path / "cache").iterdir())
    quiet = Site({BASE.format(1): (200, challenge, None)})
    assert run(tmp_path / "b", quiet)[0]["failures"] == ["stopped_at_a_challenge_page"]


def test_a_page_with_a_layout_the_reader_does_not_know_is_listed_and_nothing_is_read_from_it(tmp_path):
    site = Site({BASE.format(1): page(layout=False), BASE.format(2): page(with_list=False)})
    manifest, records = run(tmp_path, site, ids=(1, 2))
    assert [r["page_id"] for r in records] == ["2"] and manifest["pages_with_a_layout_not_known"] == ["regjeringen:consultation:1"]
    assert manifest["failures"] == ["page_layout_not_known"]
    assert pages.read_page("<html><body class='page-horing'><p>ingen statusboks</p></body></html>") is None


def test_a_page_without_reference_result_or_responses_is_still_read(tmp_path):
    site = Site({BASE.format(1): page(reference="uten nummer", result=False, with_list=False)})
    manifest, (record,) = run(tmp_path, site)
    assert record["ministry_case"] is None and record["result_links"] == [] and record["responses"] is None
    assert record["has_a_list_of_responses"] is False and "horingsresultat" not in record["sections"] and manifest["ok"]


def test_a_page_that_is_gone_and_a_site_that_fails_are_told_apart(tmp_path):
    site = Site({BASE.format(1): (404, "", None), BASE.format(2): (500, "", None)})
    manifest, records = run(tmp_path, site)
    assert manifest["pages_gone"] == ["regjeringen:consultation:1"] and records == []
    with pytest.raises(report.SourceError):
        run(tmp_path / "b", site, ids=(2,))
