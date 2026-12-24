"""KOSTRA figures tied to a section, on the section's page (issue #233, persona task P-2). The rows have the shape of
/v1/sections/{id}/kostra-indicators as its builder described it; the figures here are made for the test."""

from __future__ import annotations

import shutil

import pytest

from test_rundskriv_comments_portal import find, render, text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
BLOCK = '((b, code) => kostraIndicators(b, code) || document.createElement("nothing"))'
ROW = {"table_number": "13124", "table_title": "Prøvetabell", "table_page": "https://www.ssb.no/statbank/table/13124", "year": "2025", "contents_label": "Saker med tilsyn",
       "kommuner": 4, "kommuner_above_zero": 2, "kommuner_zero": 1, "kommuner_without_figure": 1, "ssb_marks": {}, "sum_over_kommuner": 7,
       "figures": [{"region_code": "0001", "region_name": "Prøvestad", "figure": 5, "ssb_mark": None}, {"region_code": "0002", "region_name": "Prøvik", "figure": 0, "ssb_mark": None},
                   {"region_code": "0003", "region_name": "Prøvdal", "figure": None, "ssb_mark": ".."}, {"region_code": "0004", "region_name": "Prøvnes", "figure": 2, "ssb_mark": None}],
       "tie_basis": "project_reading", "review_status": "unreviewed"}
BODY = {"data": [ROW], "caveats_nb": ["Et tall sier ikke om kommunen oppfyller plikten."], "caveats": ["x"]}


def show(code=None, body=BODY):
    return render(BLOCK, {"__args": [body, code]})


def test_the_table_its_number_and_the_year_stand_together_with_the_way_to_ssb():
    said = text(show())
    assert "SSB, KOSTRA-tabell 13124: Prøvetabell, tall for 2025. Overskriften er SSBs egne ord for det som er talt." in said and "Saker med tilsyn · 2025" in said
    assert [a["attrs"]["href"] for a in find(show(), "a") if a["attrs"]["href"].startswith("https://")] == ["https://www.ssb.no/statbank/table/13124"]


def test_the_tie_is_marked_not_validated_and_the_figure_is_not_called_compliance():
    said = text(show())
    assert "Ikke validert" in said and "Tallene er SSBs egne" in said and "Det usikre er koblingen" in said
    assert "Et tall sier ikke om en kommune oppfyller plikten." in said
    for claim in ("årsverk", "oppfyller ikke", "bryter", "mangler tilsyn"):
        assert claim not in said, claim


def test_the_readers_own_kommune_is_shown_with_its_figure():
    assert "Prøvestad: 5" in text(show("0001"))
    assert "Prøvik: 0" in text(show("0002")), "a figure of zero is a figure"


def test_a_kommune_without_a_figure_is_never_shown_as_zero():
    said = text(show("0003"))
    assert "Prøvdal: SSB har ikke noe tall for kommunen i 2025 (SSBs merke: «..»). Det er ikke det samme som null." in said
    assert "Prøvdal: 0" not in said


def test_the_counts_keep_zero_and_no_figure_apart():
    assert "2 kommuner har et tall over null, 1 har null, og 1 har ikke noe tall hos SSB. Å mangle tall er ikke det samme som null." in text(show())


def test_without_a_chosen_kommune_the_block_says_where_to_choose_one_and_an_unknown_one_is_said():
    assert "Velg en kommune på kommunesiden for å se dens eget tall her." in text(show())
    assert "Kommunen du har valgt, står ikke i tabellen." in text(show("9999"))


def test_a_section_without_rows_and_a_build_without_the_table_show_nothing():
    assert show(body={"data": []})["tag"] == "nothing" and show(body=None)["tag"] == "nothing"


def test_the_mark_stands_on_the_tie_and_not_on_ssbs_figures():
    """The owner, 22 Dec 2026: the figures are real source data from SSB, so they carry no mark; the uncertainty is the tie.
    The tie is a draft in the data (review_status unreviewed), so "Ikke validert" stays on the page, on the tie line (AGENTS.md rule 4)."""
    two = {**BODY, "data": [ROW, {**ROW, "contents_label": "Omsøkte tiltak med tilsyn", "tie_basis": "label_names_the_section"}]}
    block = show(None, two)
    assert text(find(block, "h3")[0]) == "Tall fra SSB (KOSTRA)"
    assert all("Ikke validert" not in text(h) for h in find(block, "h3") + find(block, "h4"))
    ties = [p for p in find(block, "p") if "tie" in (p["attrs"].get("class") or "")]
    assert [text(p) for p in ties] == [
        "Ikke validert Koblingen mellom dette KOSTRA-tallet og paragrafen er prosjektets egen lesning, ikke kontrollert av en person.",
        "Ikke validert Koblingen mellom dette KOSTRA-tallet og paragrafen: SSBs egen tekst for tallet nevner paragrafen. Ingen person har kontrollert koblingen."]
    assert all(find(p, "span")[0]["attrs"]["class"] == "tag warn merke-ikke-validert" for p in ties)
    for word in ("best", "dårligst", "rangering", "topp", "bunn", "flest", "færrest"):
        assert word not in text(block).lower(), word


def test_only_an_address_at_ssb_is_linked():
    for page in ("javascript:alert(1)", "https://evil.example/ssb.no", "http://www.ssb.no/statbank/table/13124", None):
        block = show(None, {**BODY, "data": [{**ROW, "table_page": page}]})
        assert [a["attrs"]["href"] for a in find(block, "a") if not a["attrs"]["href"].startswith("#")] == [], page


# --- the day the figures were read (issue #547) ------------------------------------------------------------------------------

def _from(*days, source="ssb-kostra"):
    return [{"input": f"i{n}", "source": source, "attribution": "Kilde: Statistisk sentralbyrå", "licence": "x", "licence_verified": False, "retrieved_at": d} for n, d in enumerate(days)]


def test_the_block_says_which_day_the_figures_were_read_and_nothing_when_that_is_not_known():
    assert "Tall hentet fra SSB 11.12.2026." in text(show(body={**BODY, "provenance": _from("2026-12-11")}))
    assert "Tall hentet" not in text(show()) and "Tall hentet" not in text(show(body={**BODY, "provenance": _from(None)}))


def test_the_line_of_sources_has_the_day_of_ssbs_figures_and_of_no_other_source():
    said = text(render("openableSources", _from("2026-12-23", "2026-12-11", "2026-12-23")))
    assert said.endswith(". Tall hentet fra SSB 11.12.2026 og 23.12.2026.")
    assert "Tall hentet" not in text(render("openableSources", _from("2026-12-23", source="stortinget")))
