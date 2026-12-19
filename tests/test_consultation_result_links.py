"""Links a consultation page states to what came of it (law chain step 7, first part). No network."""

from __future__ import annotations

import json

import pytest

from ogl_ontology.lawchain import consultation_result_links, result_target

PAGE = "https://www.regjeringen.no/no/dokumenter/horing-om-noe/id{}/"
PROP = "https://www.regjeringen.no/no/dokumenter/prop.-42-l-20252026/id3150000/"


def page(number, hrefs, sections=("horingsresultat", "horingsbrev", "horingssvar")):
    return {"id": f"regjeringen:consultation:{number}", "url": PAGE.format(number), "sections": list(sections),
            "result_links": [{"href": href, "text": f"Tekst {n}"} for n, href in enumerate(hrefs)],
            "provenance": {"source": "regjeringen", "source_url": PAGE.format(number)}}


@pytest.mark.parametrize("href, kind, target, proposition", [
    ("https://lovdata.no/dokument/LTI/forskrift/2025-02-24-365", "regulation", "forskrift:2025-02-24-365", None),
    ("https://lovdata.no/dokument/SF/forskrift/2009-06-10-636", "regulation", "forskrift:2009-06-10-636", None),
    ("https://lovdata.no/forskrift/2026-04-17-615", "regulation", "forskrift:2026-04-17-615", None),
    ("https://lovdata.no/LTI/forskrift/2025-12-17-2624", "regulation", "forskrift:2025-12-17-2624", None),
    ("https://lovdata.no/dokument/LTI/lov/2026-06-19-58", "law", "law:2026-06-19-58", None),
    ("https://lovdata.no/dokument/NL/lov/1814-05-17/KAPITTEL_5#§100", "law", "law:1814-05-17-0", None),
    (PROP, "proposition_page", "regjeringen:page:3150000", {"number": 42, "letter": "L", "session": "2025-2026"}),
    ("https://www.regjeringen.no/no/dokumenter/prop.-63-ls-20252026/id3154474/?ch=1", "proposition_page", "regjeringen:page:3154474",
     {"number": 63, "letter": "LS", "session": "2025-2026"}),
    ("https://www.regjeringen.no/no/aktuelt/ny-forskrift/id3101010/", "government_page", "regjeringen:page:3101010", None),
    ("https://www.regjeringen.no/no/dokumenter/prop.-9-l-20252029/id3101011/", "government_page", "regjeringen:page:3101011", None),
    ("https://www.regjeringen.no/contentassets/abc/vedtak.pdf", "other", None, None),
    ("https://example.org/x", "other", None, None),
])
def test_a_result_is_named_from_its_address_alone(href, kind, target, proposition):
    assert result_target(href) == {"kind": kind, "id": target, "proposition": proposition}


def test_a_link_is_written_only_where_the_page_states_it_with_the_page_and_the_direction():
    links, summary = consultation_result_links([page(1, [PROP]), page(2, []), page(3, [], sections=("horingsbrev",))])
    (link,) = links
    assert link["type"] == "HAR_HORINGSRESULTAT" and link["link_class"] == "asserted" and link["method"] == "source_asserted"
    assert link["asserted_by"] == "regjeringen" and link["confidence"] is None and len(link["id"]) == 25
    assert (link["from"], link["to"]) == ("regjeringen:consultation:1", "regjeringen:page:3150000")
    assert link["stated_on"] == PAGE.format(1) and link["direction"] == "consultation_page_to_result"
    assert link["href"] == PROP and link["text_as_written"] == "Tekst 0"
    assert link["proposition_in_the_address"] == {"number": 42, "letter": "L", "session": "2025-2026"}
    assert summary["consultation_pages_read"] == 3 and summary["pages_with_a_result_section"] == 2
    assert summary["pages_with_a_stated_result_link"] == 1 and summary["pages_without_a_stated_result_link"] == 2


def test_many_to_many_is_kept():
    regulation = "https://lovdata.no/dokument/LTI/forskrift/2025-02-24-365"
    links, summary = consultation_result_links([page(1, [PROP, regulation, PROP]), page(2, [PROP])])
    assert [(l["from"].rsplit(":", 1)[-1], l["to"]) for l in links] == [
        ("1", "forskrift:2025-02-24-365"), ("1", "regjeringen:page:3150000"), ("2", "regjeringen:page:3150000")]
    assert summary["links"] == 3 and summary["consultations_with_more_than_one_result"] == 1
    assert summary["results_named_by_more_than_one_consultation"] == 1
    assert summary["links_by_target_kind"] == {"proposition_page": 2, "regulation": 1}


def test_a_link_to_a_file_is_listed_and_gives_no_link():
    links, summary = consultation_result_links([page(1, ["https://www.regjeringen.no/contentassets/abc/vedtak.pdf"])])
    assert links == [] and summary["pages_with_a_stated_result_link"] == 0
    assert summary["result_links_to_something_else"] == [{"consultation": "regjeringen:consultation:1",
                                                          "href": "https://www.regjeringen.no/contentassets/abc/vedtak.pdf"}]


def test_nothing_says_a_consultation_was_dropped_or_that_anyone_had_influence():
    links, summary = consultation_result_links([page(1, [PROP]), page(2, [])])
    everything = json.dumps([links, summary], ensure_ascii=False).lower()
    for word in ("dropped", "ignored", "abandoned", "influence", "henlagt", "påvirk"):
        assert word not in everything
    assert "says nothing about what became of the consultation" in summary["without_a_link"]
    assert "is not read" in summary["direction"]


def test_a_law_or_regulation_target_says_whether_it_is_in_the_graph():
    pages = [page(1, ["https://lovdata.no/dokument/SF/forskrift/2009-06-10-636", "https://lovdata.no/dokument/LTI/forskrift/2025-02-24-365", PROP])]
    links, summary = consultation_result_links(pages, documents={"forskrift:2009-06-10-636"})
    assert {l["to"]: l["target_in_graph"] for l in links} == {
        "forskrift:2009-06-10-636": True, "forskrift:2025-02-24-365": False, "regjeringen:page:3150000": None}
    assert summary["law_and_regulation_targets_in_the_graph"] == 1 and summary["law_and_regulation_targets_not_in_the_graph"] == 1
    links, summary = consultation_result_links(pages)
    assert all(l["target_in_graph"] is None for l in links) and summary["law_and_regulation_targets_checked_against_the_graph"] is False
