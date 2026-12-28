"""Samme framtid: which kommuner face the same change (issue #592). The figures are SSB's (tables 07459, 14746 and 12367), read on 24 Dec 2026."""

from __future__ import annotations

import json
import re

import pytest

from ogl_publish import api, ssbexact
from test_kommune_brief import held, with_briefs
from test_publish import get, load
from test_rundskriv_comments_portal import find, needs_node, render, text

# number, name, residents 2026 and 2040: all, 19-66, 80+; home services: net in 1000 kroner, and kroner per resident aged 80 and over
KOMMUNER = [
    ("0301", "Oslo - Oslove", [728714, 811754], [502587, 541450], [25825, 43862], [8633828, 334321]),
    ("1106", "Haugesund", [38663, 40635], [24210, 24047], [1909, 3206], [557146, 291852]),
    ("1149", "Karmøy", [43990, 45086], [26399, 25682], [2205, 3493], [705684, 320038]),
    ("1505", "Kristiansund", [24479, 24202], [14757, 13845], [1369, 2405], [515408, 376485]),
    ("1506", "Molde", [33291, 34469], [19743, 19438], [1968, 3270], [522500, 265498]),
    ("1508", "Ålesund", [59663, 62214], [37114, 37032], [2925, 4884], [998473, 341358]),
    ("1804", "Bodø", [53638, 54121], [33794, 32178], [2649, 4337], [799369, 301763]),
    ("3103", "Moss", [53207, 58786], [32449, 33953], [3088, 4917], [1000547, 324011]),
    ("3107", "Fredrikstad", [86243, 92551], [52776, 53777], [4594, 7557], [1376411, 299611]),
    ("3212", "Nesodden", [21005, 23239], [12434, 13075], [955, 1911], [232342, 243290]),
    ("3905", "Tønsberg", [60246, 65636], [37087, 38562], [3155, 5205], [988405, 313282]),
    ("3907", "Sandefjord", [67062, 71731], [40542, 41587], [3770, 5952], [1096763, 290919]),
    ("3909", "Larvik", [49022, 51242], [28875, 28741], [3023, 5156], [645451, 213513]),
    ("4032", "Fyresdal", [1274, 1281], [749, 697], [78, 132], [25015, 320705]),
    ("4203", "Arendal", [46603, 47734], [27981, 27411], [2576, 4539], [759892, 294989]),
]
LINE = {"id": "cost:omsorg-hjemme", "label": "Hjemmetjenester", "group_id": "group:age:80+", "year": "2025", "residents_year": "2026", "planning_group": True,
        "exact": {"net": ssbexact.BASE + "12367/data?region={code}&x=1", "residents": None}}
PAGE = {"from": "2026", "to": "2040", "lines": [LINE], "exact": {g: [ssbexact.BASE + f"07459/{i}?region={{code}}&x=1", ssbexact.BASE + f"14746/{i}?region={{code}}&x=1"] for i, g in enumerate(("all", "19-66", "80+"))}}
LIKE_ALESUND = ["1149", "1804", "3103", "3107", "3905", "3907", "3909", "4203"]
PICK = "((rows, code, limits, without) => el('p', {}, sameKommuner(rows, rows.find(k => k.region_code === code), limits, without).map(k => k.region_code).join(' ')))"


def rows() -> list[dict]:
    return [{"region_code": c, "region_name": n, "residents": {"all": a, "19-66": w, "80+": o}, "spending": {LINE["id"]: s}} for c, n, a, w, o, s in KOMMUNER]


def alike(code: str, size: float = 1.5, old: float = 10, work: float = 5, without: str | None = None, of: list[dict] | None = None) -> list[str]:
    return text(render(PICK, {"__args": [of or rows(), code, {"size": size, "old": old, "work": work}, without]})).split()


def drawn(code: str, of: list[dict] | None = None, page: dict = PAGE) -> dict:
    name = next(k[1] for k in KOMMUNER if k[0] == code)
    return render("((side, k) => sameFuture(side, k))", {"__args": [{"data": of or rows(), "page": page}, {"code": code, "name": name}]})


@needs_node
def test_alesund_shares_its_future_with_eight_and_none_is_a_neighbour():
    assert alike("1508") == LIKE_ALESUND
    by = {k["region_code"]: k["residents"] for k in rows()}   # the same, worked out here
    change = lambda c, g: (by[c][g][1] / by[c][g][0] - 1) * 100  # noqa: E731
    assert LIKE_ALESUND == [c for c in by if c != "1508" and max(by[c]["all"][0] / by["1508"]["all"][0], by["1508"]["all"][0] / by[c]["all"][0]) <= 1.5
                            and abs(change(c, "80+") - change("1508", "80+")) <= 10 and abs(change(c, "19-66") - change("1508", "19-66")) <= 5]


@needs_node
def test_likeness_goes_both_ways_and_a_tighter_limit_never_adds_one():
    assert all("1508" in alike(code) for code in LIKE_ALESUND)
    for tighter in ({"size": 1.25}, {"old": 5}, {"work": 3}):
        assert set(alike("1508", **tighter)) < set(LIKE_ALESUND)


@needs_node
def test_a_kommune_exactly_on_the_limit_is_inside_and_one_without_figures_is_never_alike():
    def one(code, everyone, old):
        return {"region_code": code, "region_name": code, "residents": {"all": [everyone, 1], "19-66": [100, 100], "80+": old}, "spending": {}}
    made = [one("0001", 1000, [100, 150]), one("0002", 1500, [100, 160]), one("0003", 1501, [100, 150]), one("0004", 1000, [100, None]), one("0005", 1000, [0, 5])]
    assert alike("0001", of=made) == ["0002"]


@needs_node
def test_the_page_shows_the_kommune_first_then_the_others_by_number_with_every_figure_at_ssb():
    box = drawn("1508")
    assert "8 kommuner er omtrent like store som Ålesund og får omtrent samme endring fram til 2040, i SSBs framskriving." in text(box)
    names = [text(find(tr, "th")[0]) for tr in find(find(box, "tbody")[0], "tr")]
    assert names == ["Ålesund", *(next(k[1] for k in KOMMUNER if k[0] == c) for c in LIKE_ALESUND)]
    links = [a["attrs"]["href"] for a in find(find(box, "tbody")[0], "a")]
    assert [h for h in links if h.startswith("#")] == ["#kommune/" + c for c in LIKE_ALESUND]
    assert len([h for h in links if h.startswith(ssbexact.BASE)]) == 9 * 6 and "{code}" not in json.dumps(links) and any("region=1804&" in h for h in links)
    first = re.sub(r"\s", " ", text(find(find(box, "tbody")[0], "tr")[0]))
    assert "2 925 → 4 884+67 %" in first and "998,5 mill. kr" in first and "341 358 kr" in first


@needs_node
def test_the_page_says_what_same_means_and_ranks_nothing():
    said = text(drawn("1508"))
    for words in ("Dette er ingen rangering.", "Ulik utgift er verken sløsing eller bedre tjenester", "Grensene er prosjektets valg, ikke SSBs", "SSBs hovedalternativ", "Beløpet per innbygger har prosjektet regnet ut"):
        assert words in said


@needs_node
def test_an_age_we_chose_is_said_beside_the_table_and_not_in_the_fold():   # issue #221
    words, inside = "Loven setter ingen aldersgrense for disse tjenestene. 80 år og eldre er prosjektets eget valg", lambda box: "".join(text(d) for d in find(box, "details"))
    box = drawn("1508")
    assert words in text(box) and "også yngre mottar tjenestene" in text(box) and words not in inside(box)
    assert words not in text(drawn("1508", page={**PAGE, "lines": [{**LINE, "planning_group": False}]})), "where the law sets the age, nothing is said"
    assert words not in text(drawn("0301")), "no table, no figure to say it of"


@needs_node
def test_a_kommune_with_none_is_told_which_limit_shuts_them_out():
    box = drawn("0301")
    assert "Ingen kommune ligner Oslo - Oslove innenfor alle de tre grensene." in text(box) and not find(box, "table")
    assert [text(li) for li in find(box, "li")][:3] == [f"Uten grensen for {words}: {len(alike('0301', without=key))}" for key, words in
                                                        (("size", "størrelsen"), ("old", "endringen i innbyggere på 80 år og eldre"), ("work", "endringen i innbyggere 19–66 år"))]


@needs_node
def test_a_kommune_without_all_its_figures_says_so():
    made = rows()
    next(k for k in made if k["region_code"] == "1508")["residents"]["80+"][1] = None
    assert "SSB har ikke alle innbyggertallene for Ålesund" in text(drawn("1508", made))


def test_the_route_has_each_kommune_by_number_with_an_address_per_figure(tmp_path):
    body = get(api.Api(load(with_briefs(tmp_path, held()).write(tmp_path / "builds"), tmp_path / "served")), "/v1/kommuner")
    assert [k["region_code"] for k in body["data"]] == sorted(k["region_code"] for k in body["data"]) and body["page"]["from"] == "2026" and body["page"]["to"] == "2040"
    oslo = next(k for k in body["data"] if k["region_code"] == "0301")
    assert set(oslo["residents"]) == {"all", "19-66", "80+"} and oslo["residents"]["80+"] == [90, 92] and "score" not in json.dumps(body["data"])
    today, ahead = body["page"]["exact"]["80+"]
    assert today.replace("{code}", "0301") == ssbexact.residents("0301", "80+", "2026", 1)["url"]
    assert ahead.replace("{code}", "0301") == ssbexact.residents("0301", "80+", "2040", 1, "MMMM")["url"]
    line = body["page"]["lines"][0]
    assert isinstance(line["planning_group"], bool)
    assert line["exact"]["net"] is None or line["exact"]["net"].count("{code}") == 1
    assert body["caveats"] == [api.SIDE_BY_SIDE_IS]
