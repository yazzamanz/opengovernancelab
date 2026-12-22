"""The search finds services and kommuner beside the words of the law, and never ends in nothing (issue #462).

The services are the repository's own curated list. No network.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from test_portal_failed_fetch import needs_chrome, used  # noqa: F401  (the fixture that uses the page while requests fail)
from test_rundskriv_comments_portal import needs_node, render, text

ROOT = Path(__file__).resolve().parents[1]
FRONT = (ROOT / "site" / "portal" / "src" / "front.js").read_text("utf-8")
TYPES = [{"id": t["id"], "label": t["label_nb"], "recipients": t.get("recipients_nb")} for t in
         json.loads((ROOT / "core/ontology/ogl_ontology/services/data/service_types.json").read_text("utf-8"))["service_types"]]
KOMMUNER = [{"code": "4032", "name": "Fyresdal"}, {"code": "0301", "name": "Oslo - Oslove"}, {"code": "1121", "name": "Time"}, {"code": "3238", "name": "Nannestad"}]
SERVICES = '((types, q) => el("p", {}, servicesFor(types, q).map(t => t.label + "|")))'
PLACES = '((kommuner, q) => el("p", {}, kommunerFor(kommuner, q).map(k => k.name + "|")))'


def services(q: str) -> list[str]:
    return text(render(SERVICES, {"__args": [TYPES, q]})).split("|")[:-1]


def places(q: str) -> list[str]:
    return text(render(PLACES, {"__args": [KOMMUNER, q]})).split("|")[:-1]


@needs_node
@pytest.mark.parametrize("q, first", [
    ("kutt i barnehage", "Plass i barnehage"),
    ("barnehageloven", "Plass i barnehage"),
    ("sykehjem", "Plass i sykehjem"),
    ("sjukeheim", "Plass i sykehjem"),
    ("eldreomsorg", "Plass i sykehjem"),
    ("byggeløyve", "Behandling av byggesøknader"),
    ("BPA", "Brukerstyrt personlig assistanse"),
])
def test_everyday_words_find_the_service(q, first):
    assert services(q)[0].startswith(first)


@needs_node
@pytest.mark.parametrize("q", ["tid", "kommune", "rett til", "jernbane", "xyzzy"])
def test_words_that_name_no_service_find_none(q):
    assert services(q) == []


@needs_node
def test_a_word_is_not_found_inside_another_word_that_means_something_else():
    assert not [s for s in services("eldre") if "foreldrebetaling" in s]


@needs_node
@pytest.mark.parametrize("q, found", [
    ("Fyresdal", ["Fyresdal"]), ("fyresdal kommune", ["Fyresdal"]), ("oslo", ["Oslo - Oslove"]), ("Nann", ["Nannestad"]), ("barnehage i Fyresdal", ["Fyresdal"]),
    ("tid og time", []), ("Nan", []), ("kommune", []),
])
def test_a_kommune_is_found_by_its_name(q, found):
    assert places(q) == found


@needs_node
def test_every_line_of_the_hand_written_list_leads_to_a_service():
    """A line that finds nothing is a line the list of services has left behind."""
    lines = json.loads(text(render('(() => el("p", {}, JSON.stringify(SAME_SERVICE)))', {"__args": []})))
    labels = [t["label"].lower() for t in TYPES]
    for said, starts in lines:
        for start in starts:
            assert [x for x in labels if x.startswith(start) or " " + start in x], start
    words = [w for said, _ in lines for w in said]
    assert len(words) == len(set(words))


@needs_node
def test_the_services_are_marked_as_not_validated_and_the_rest_can_be_opened():
    node = render("besideBlock", {"__args": [{"types": TYPES, "kommuner": KOMMUNER}, "barnehage i Fyresdal"]})
    said = text(node)
    assert said.startswith("Kommune") and "Ikke validert" in said and said.index("Fyresdal") < said.index("Tjenester")
    assert "#kommune/4032" in json.dumps(node)
    many = text(render("besideBlock", {"__args": [{"types": TYPES, "kommuner": []}, "opplæring"]}))
    assert "Vis " in many and " til" in many
    assert render("besideBlock", {"__args": [{"types": TYPES, "kommuner": KOMMUNER}, "jernbane"]}) is None


@needs_node
def test_no_hits_is_never_a_dead_end():
    areas = [{"id": "service_area:barnehage", "label": "Barnehage"}]
    alone = json.dumps(render("noHits", {"__args": ["section", "xyzzy", areas, None]}), ensure_ascii=False)
    assert "Eller velg herfra:" in alone and "#service-area/" in alone and "#kommune" in alone and "#lover" in alone and "Prøv" not in alone
    words = text(render("noHits", {"__args": ["section", "kutt i barnehage", areas, {}]}))
    assert "Prøv ett ord om gangen: «kutt», «barnehage»." in words and "Eller velg herfra" not in words
    assert "Prøv også «sykehjem»." in text(render("noHits", {"__args": ["section", "sjukeheim", areas, {}]}))


@needs_chrome
def test_services_that_could_not_be_fetched_are_told_as_that_and_a_new_try_shows_them(used):  # noqa: F811
    assert "Vi fikk ikke hentet tjenestene og kommunene akkurat nå." in used["beside"] and "treff i lovteksten" in used["beside"]
    assert used["besideAgain"].startswith("Tjenester") and "Prøving for barn" in used["besideAgain"]
    assert used["cited"] is False   # a citation has said which section it wants


def test_lovdata_is_named_as_the_source_of_the_word_hits_and_not_of_the_services():
    assert "near ? openableSources(body.provenance) : null" in FRONT
