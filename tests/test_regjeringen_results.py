"""The weekly read of which finished consultations state a result. No network. Every name in the made-up pages is invented."""

from __future__ import annotations

import json

import pytest

from regjeringen import consultations, pages
from regjeringen.__main__ import PageFetcher, due_for_reading, main, run_results

HEAD = "Høringsnavn;Url;Departement;Utsendt;Frist;Dager;Status"
BASE = "https://www.regjeringen.no/no/dokumenter/horing/id{}/"
INVITED = "Kari Oppdiktet Nordmann"


def row(page, sent, status="Ferdigbehandlet"):
    return f"Høring {page};{BASE.format(page)};Finansdepartementet;{sent};2030-01-01;90;{status}"


def index(*rows):
    return ("\ufeff" + "\r\n".join([HEAD, *rows]) + "\r\n").encode("utf-8")


def page(result=True):
    box = ('<div class="factbox-content"><div id="horingsresultat"></div><ul><li>'
           '<a href="/no/dokumenter/prop.-42-l-20252026/id3150000/">Prop. 42 L (2025–2026)</a></li></ul></div>') if result else ""
    return ('<html><head><meta name="DC.Title" content="Høring om noe"><meta name="DC.Creator" content="Finansdepartementet"></head>'
            f'<body class="page-horing"><div class="horing-meta">Status: Ferdigbehandlet</div>{box}'
            f'<div class="factbox-content"><div id="horingsinstanser"></div><p>{INVITED}</p></div>'
            '<div class="factbox-content"><div id="horingssvar"></div><a href="?showSvar=true">Se svarene</a></div></body></html>')


class Site:
    def __init__(self, file, answers):
        self.file, self.answers, self.asked, self.slept = file, answers, [], []

    def get(self, address):
        self.asked.append(address)
        return self.file

    def http(self, address):
        self.asked.append(address)
        answer = self.answers[address]
        return answer if isinstance(answer, tuple) else (200, answer, None)

    def run(self, tmp_path, at, state=None, **rule):
        out = tmp_path / at
        fetcher = PageFetcher(tmp_path / ("cache-" + at), pause=3.0, http=self.http, sleep=self.slept.append)
        manifest = run_results(out, state or tmp_path / "none.jsonl", rule.pop("since_year", 2024), get=self.get, fetcher=fetcher,
                               retrieved_at=at + "T00:00:00Z", **rule)
        return manifest, out / "consultation_results.jsonl"


def records(path):
    return {r["page_id"]: r for r in map(json.loads, path.read_text("utf-8").splitlines())}


def test_only_finished_consultations_since_the_year_are_read_newest_first_and_only_their_own_page(tmp_path):
    site = Site(index(row(1, "2025-01-06"), row(2, "2025-03-03", "Under behandling"), row(3, "2026-02-02"), row(4, "2023-05-05"), row(5, "2026-11-02", "På høring")),
                {BASE.format(1): page(), BASE.format(3): page(result=False)})
    manifest, written = site.run(tmp_path, "2026-12-21")
    assert manifest["ok"] and site.asked == [consultations.URL, BASE.format(3), BASE.format(1)] and site.slept == [3.0]
    assert manifest["requests"] == 3 and manifest["pages_due"] == 2 and manifest["pages_left_for_a_later_run"] == 0
    assert not any("?" in address for address in manifest["addresses_requested"])
    got = records(written)
    assert set(got) == {"1", "3"} and got["3"]["result_links"] == [] and got["1"]["read_on"] == "2026-12-21"
    assert got["1"]["result_links"] == [{"href": "https://www.regjeringen.no/no/dokumenter/prop.-42-l-20252026/id3150000/", "text": "Prop. 42 L (2025–2026)"}]
    assert manifest["consultations_with_a_result_first_seen_in_this_run"] == ["regjeringen:consultation:1"]
    # the page names a body invited to answer; nothing of that is in what is written
    assert INVITED not in written.read_text("utf-8") and INVITED not in json.dumps(manifest, ensure_ascii=False)
    # the fields the link writer of ogl_ontology reads
    assert {"id", "url", "sections", "result_links", "provenance"} <= set(got["1"])


def test_a_run_reads_at_most_its_budget_and_says_what_is_left(tmp_path):
    site = Site(index(*(row(n, f"2025-01-{n:02d}") for n in range(1, 6))), {BASE.format(n): page(result=False) for n in range(1, 6)})
    manifest, written = site.run(tmp_path, "2026-12-21", budget=2)
    assert manifest["ok"] and set(records(written)) == {"5", "4"} and manifest["pages_left_for_a_later_run"] == 3
    again, later = site.run(tmp_path, "2026-12-28", state=written, budget=2)
    assert set(records(later)) == {"5", "4", "3", "2"} and again["pages_known_before"] == 2 and again["pages_left_for_a_later_run"] == 1


def test_a_page_with_a_result_is_not_read_again_and_one_without_is_read_again_after_a_while(tmp_path):
    site = Site(index(row(1, "2025-01-06"), row(2, "2025-02-06"), row(3, "2025-03-03", "Under behandling")),
                {BASE.format(1): page(), BASE.format(2): page(result=False), BASE.format(3): page()})
    _, first = site.run(tmp_path, "2026-06-01")
    site.asked.clear()
    week_after, second = site.run(tmp_path, "2026-06-08", state=first)
    assert site.asked == [consultations.URL] and week_after["pages_due"] == 0 and records(second) == records(first)
    # the ministry marks number 3 finished, and half a year has gone since number 2 was read without a result
    site.file = index(row(1, "2025-01-06"), row(2, "2025-02-06"), row(3, "2025-03-03"))
    site.answers[BASE.format(2)] = page()
    site.asked.clear()
    later, third = site.run(tmp_path, "2026-12-07", state=second)
    assert site.asked == [consultations.URL, BASE.format(3), BASE.format(2)]
    got = records(third)
    assert got["2"]["times_read"] == 2 and got["2"]["result_links"] and got["1"]["read_on"] == "2026-06-01"
    assert later["consultations_with_a_result_first_seen_in_this_run"] == ["regjeringen:consultation:3", "regjeringen:consultation:2"]


def test_a_consultation_sent_long_ago_is_not_read_again():
    listed = [{"id": "a", "page_id": "1", "sent": "2020-01-01", "year_sent": 2020, "status_as_written": "Ferdigbehandlet"}]
    known = {"a": {"result_links": [], "read_on": "2025-01-01"}}
    assert due_for_reading(listed, known, "2026-12-21", 2019, 180, 5 * 365) == []
    assert due_for_reading(listed, known, "2024-12-21", 2019, 180, 5 * 365) == []   # read after that day: nothing to do
    assert due_for_reading(listed, known, "2026-12-21", 2019, 180, 8 * 365) == listed


def test_a_challenge_page_stops_the_run_and_what_was_read_is_kept(tmp_path):
    site = Site(index(row(1, "2025-01-06"), row(2, "2025-02-06")), {BASE.format(2): page(), BASE.format(1): (403, "<html>Just a moment</html>", None)})
    manifest, written = site.run(tmp_path, "2026-12-21")
    assert not manifest["ok"] and manifest["failures"] == ["stopped_at_a_challenge_page"] and set(records(written)) == {"2"}


def test_a_layout_the_reader_does_not_know_fails_the_run_and_gives_no_record(tmp_path):
    site = Site(index(row(1, "2025-01-06")), {BASE.format(1): "<html><body class='page-article'>Noe annet</body></html>"})
    manifest, written = site.run(tmp_path, "2026-12-21")
    assert manifest["failures"] == ["page_layout_not_known"] and written.read_text("utf-8") == ""


def test_the_weekly_read_cannot_ask_for_a_list_of_responses():
    assert pages.allowed_page(BASE.format(1)) == BASE.format(1)
    for address in (BASE.format(1) + "?showSvar=true", BASE.format(1) + "?uid=1", "https://www.regjeringen.no/no/aktuelt/id1/"):
        with pytest.raises(pages.NotAllowed):
            pages.allowed_page(address)


def test_the_command_refuses_a_rule_that_makes_no_sense(tmp_path, capsys):
    with pytest.raises(SystemExit):
        main(["consultation-results", "--state", str(tmp_path / "s"), "--out", str(tmp_path), "--since-year", "2022", "--reread-days", "0"])
