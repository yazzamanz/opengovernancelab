"""What a proposition says about consultations. All text here is made up."""
import json

import pytest

from regjeringen import propositions
from regjeringen.__main__ import PageFetcher, run_propositions

PAGE = "https://www.regjeringen.no/no/dokumenter/prop.-1-l-20252026/id1234567/"


def chapter(number, body, chapters=3):
    links = "".join(f'<a href="/no/dokumenter/prop.-1-l-20252026/id1234567/?ch={n}">k</a>' for n in range(1, chapters + 1))
    return (f"<html><nav>{links}</nav><div class=\"longdoc-content\" data-longdoc-content data-longdoc-nav-item-current=\"{number}\">"
            f"{body}</div><div class=\"longdoc-paging\">x</div><p>Departementet sendte 1. januar 2020 på høring en bunntekst.</p></html>")


def test_only_three_address_shapes_are_allowed():
    assert propositions.allowed("https://www.regjeringen.no/id/PRP202520260001000DDDEPIS")
    assert propositions.allowed(PAGE)
    assert propositions.chapter_address(PAGE, 12) == PAGE + "?ch=12"
    for bad in (PAGE + "?uid=abc", PAGE + "?ch=1&page=2", "https://www.regjeringen.no/api/x", PAGE + "?showSvar=true",
                "https://www.regjeringen.no/no/aktuelt/x/id1/", "https://example.org/id/PRP202520260001000DDDEPIS", PAGE + "?ch=0"):
        with pytest.raises(propositions.NotAllowed):
            propositions.allowed(bad)


def test_page_and_chapters_come_from_the_chapter_links():
    assert propositions.page_and_chapters(chapter(1, "<p>x</p>", chapters=7)) == (PAGE, 7)
    assert propositions.page_and_chapters("<html>no chapters</html>") is None


def test_paragraphs_are_the_chapter_text_only():
    got = propositions.paragraphs(chapter(2, "<h1>2 Bakgrunn</h1><p>Første   avsnitt.</p><ul><li>Et punkt</li></ul>"))
    assert got == ["2 Bakgrunn", "Første avsnitt.", "Et punkt"]


def statements(*paragraphs):
    return propositions.statements(list(paragraphs))


def test_a_sending_with_date_and_deadline():
    got = statements("Kunnskapsdepartementet sendte 9. oktober 2024 på høring forslag om endringer i loven. Høringsfristen var 15. desember 2024.")
    assert [(s["sent_as_written"], s["deadline_as_written"]) for s in got["statements"]] == [("2024-10-09", "2024-12-15")]


def test_nynorsk_and_the_date_after_the_words():
    got = statements("Departementet sende forslaget på høyring 13. januar 2023. Fristen for høyringa var 13. april 2023.")
    assert [(s["sent_as_written"], s["deadline_as_written"]) for s in got["statements"]] == [("2023-01-13", "2023-04-13")]


def test_deadline_in_the_next_paragraph():
    got = statements("Finansdepartementet sendte utredningen på høring 17. januar 2022.", "Høringsfristen var 17. april 2022.")
    assert got["statements"][0]["deadline_as_written"] == "2022-04-17"


def test_two_sendings_in_one_paragraph_are_two_statements():
    got = statements("Departementet sendte forslag på høring 13. januar 2023. På bakgrunn av innspill sendte departementet "
                     "også enkelte endringsforslag på høring 20. mars 2024.")
    assert [s["sent_as_written"] for s in got["statements"]] == ["2023-01-13", "2024-03-20"]


def test_a_consultation_paper_named_by_its_date():
    got = statements("Forslagene følger opp departementets høringsnotat 2. februar 2023, se punkt 2.3.")
    assert [s["sent_as_written"] for s in got["statements"]] == ["2023-02-02"]


def test_the_date_of_a_law_is_not_a_sending_date():
    got = statements("Forslag til endringer i lov 29. juni 1990 nr. 50 om energi ble sendt på høring 26. juni 2024.")
    assert [s["sent_as_written"] for s in got["statements"]] == ["2024-06-26"]


def test_what_is_not_read():
    got = statements("Departementet tar sikte på å sende et forslag på høring våren 2025.",
                     "I 2021 ble høringsinstansene invitert til å komme med innspill.",
                     "Forslagene har ikke vært på høring, da høring anses åpenbart unødvendig.",
                     "Forslaget har ikkje vore på høyring.",
                     "Meldingen sendes på høring slik at berørte kan uttale seg.")
    assert got["statements"] == [] and got["not_consulted_sentences"] == 2


def test_an_impossible_date_is_left():
    assert statements("Departementet sendte 31. februar 2024 forslaget på høring.")["statements"] == []


class Site:
    def __init__(self, answers):
        self.answers, self.asked = answers, []

    def __call__(self, address):
        self.asked.append(address)
        return self.answers.get(address, (404, "", None))


def cases(tmp_path, *rows):
    file = tmp_path / "stortinget_law_cases_2025-2026.jsonl"
    file.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return file


def test_run_reads_every_chapter_and_keeps_only_statements(tmp_path):
    site = Site({
        # as on the site: the front page links to the first chapter only, a chapter page to all of them
        "https://www.regjeringen.no/id/PRP202520260001000DDDEPIS": (200, chapter(1, "<p>Forside</p>", chapters=1), None),
        PAGE + "?ch=1": (200, chapter(1, "<p>Proposisjonen gjelder noe.</p>"), None),
        PAGE + "?ch=2": (200, chapter(2, "<p>Departementet sendte 3. mars 2025 på høring et forslag. Høringsfristen var 3. juni 2025.</p><p>Uvedkommende tekst om Kari Eksempel.</p>"), None),
        PAGE + "?ch=3": (200, chapter(3, "<p>Forslaget om hjemmel har ikke vært på høring.</p>"), None),
    })
    fetcher = PageFetcher(tmp_path / "cache", http=site, sleep=lambda s: None, allow=propositions.allowed)
    file = cases(tmp_path, {"id": "stortinget:sak:1", "source_id": 1, "proposition_ids": ["regjeringen:PRP202520260001000DDDEPIS"]},
                 {"id": "stortinget:sak:2", "source_id": 2, "proposition_ids": []})
    manifest = run_propositions(tmp_path / "out", [file], tmp_path / "cache", fetcher=fetcher, retrieved_at="2026-12-19T00:00:00Z")
    assert manifest["ok"] and manifest["propositions_read"] == 1 and manifest["chapters_read"] == 3 and manifest["requests"] == 4
    record = json.loads((tmp_path / "out" / "proposition_consultation_statements.jsonl").read_text())
    assert record["id"] == "regjeringen:proposition:PRP202520260001000DDDEPIS" and record["cases"] == ["stortinget:sak:1"]
    assert [(s["chapter"], s["sent_as_written"], s["deadline_as_written"]) for s in record["statements"]] == [(2, "2025-03-03", "2025-06-03")]
    assert record["not_consulted_sentences"] == 1
    assert "Kari Eksempel" not in json.dumps(record) and "bunntekst" not in json.dumps(record)
    assert all(propositions.allowed(a) for a in site.asked)
    again = PageFetcher(tmp_path / "cache", http=site, sleep=lambda s: None, allow=propositions.allowed)
    assert run_propositions(tmp_path / "out", [file], tmp_path / "cache", fetcher=again)["requests"] == 0


def test_run_fails_its_check_on_an_unknown_layout_and_a_missing_chapter(tmp_path):
    site = Site({"https://www.regjeringen.no/id/PRP202520260002000DDDEPIS": (200, "<html>a pdf-only page</html>", None),
                 "https://www.regjeringen.no/id/PRP202520260001000DDDEPIS": (200, chapter(1, "<p>x</p>"), None),
                 PAGE + "?ch=1": (200, chapter(1, "<p>x</p>"), None)})
    fetcher = PageFetcher(tmp_path / "cache", http=site, sleep=lambda s: None, allow=propositions.allowed)
    manifest = run_propositions(tmp_path / "out", [], tmp_path / "cache", fetcher=fetcher,
                                proposition_ids=["PRP202520260002000DDDEPIS", "PRP202520260001000DDDEPIS", "PRP202520260003000DDDEPIS"])
    assert manifest["ok"] is False
    assert set(manifest["failures"]) == {"page_layout_not_known", "chapters_missing"}
    assert manifest["propositions_not_found"] == ["PRP202520260003000DDDEPIS"]


def test_the_consultation_fetcher_still_refuses_proposition_addresses(tmp_path):
    from regjeringen import pages
    with pytest.raises(pages.NotAllowed):
        PageFetcher(tmp_path / "cache", http=Site({}), sleep=lambda s: None).get(PAGE + "?ch=1")
