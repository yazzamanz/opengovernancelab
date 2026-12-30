"""The search finds services and kommuner beside the words of the law, and never ends in nothing (issue #462).

The services are the repository's own curated list. No network.
"""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import quote

import pytest

from ogl_ontology.services import read_drafts

from test_portal_access import _in_chrome
from test_portal_failed_fetch import needs_chrome, used  # noqa: F401  (the fixture that uses the page while requests fail)
from test_rundskriv_comments_portal import find, needs_node, render, text

ROOT = Path(__file__).resolve().parents[1]
FRONT = (ROOT / "site" / "portal" / "src" / "front.js").read_text("utf-8")
TYPES = [{"id": t["id"], "label": t["label_nb"], "recipients": t.get("recipients_nb"), "generated_by": t["generated_by"], "drafted": t["written_on"]} for t in
         read_drafts(ROOT / "core/publish/drafts/service_types.jsonl")["service_types"]]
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
    ("skule", "Grunnskoleopplæring"),
    ("rus", "Tjenester til personer med rusmiddelproblemer"),
    ("kvalifiseringsprogrammet", "Kvalifiseringsprogram"),
    ("habilitering barn", "Sosial, psykososial og medisinsk habilitering"),
    ("NAV", "Midlertidig botilbud"),
    ("byggeløyve", "Behandling av byggesøknader"),
    ("BPA", "Brukerstyrt personlig assistanse"),
])
def test_everyday_words_find_the_service(q, first):
    assert services(q)[0].startswith(first)


@needs_node
@pytest.mark.parametrize("q", ["tid", "kommune", "rett til", "jernbane", "xyzzy", "psykisk helse", "omsorgsbolig", "eiendomsskatt"])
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
def test_the_lists_add_to_what_the_letters_find_and_never_hide_it():
    assert {"Bevilling til skjenking av alkohol", "Kontroll med salg og skjenking av alkohol"} <= set(services("skjenking"))
    assert {"Skolefritidsordning (SFO)", "Skoleskyss", "Grunnskoleopplæring", "Trygt og godt skolemiljø"} <= set(services("skole"))
    assert set(services("skule")) == set(services("skole")) and "Plass i barnehage" not in services("skole")
    assert len(services("eldreomsorg")) == 3
    assert "Opplysning, råd og veiledning, med økonomisk rådgivning" in services("NAV") and len(services("NAV")) == 4


@needs_node
def test_a_word_many_services_share_finds_nothing_beside_a_word_that_says_more():
    assert not [s for s in services("byggesak dispensasjon") if "barnehage" in s] and services("byggesak dispensasjon")
    assert services("psykisk helse") == []   # met by "psykisk utviklingshemmede" alone it would be the dentist
    assert len(services("helse")) > 3   # alone it is what the reader asked for


@needs_node
def test_a_service_is_found_by_the_name_of_its_area():
    types = [{"id": "a", "label": "Prøving", "recipients": None, "area_label": "Helse- og omsorgstjenester"}, {"id": "b", "label": "Annet", "recipients": None, "area_label": ""}]
    assert text(render(SERVICES, {"__args": [types, "omsorg"]})) == "Prøving|"
    assert "Tjenesteområde: Helse- og omsorgstjenester" in text(render("besideBlock", {"__args": [{"types": types, "kommuner": []}, "omsorg"]}))


@needs_node
def test_the_lists_are_marked_as_an_unreviewed_draft_and_the_page_says_when_one_was_used():
    marks = json.loads(text(render('(() => el("p", {}, JSON.stringify(WORD_LISTS)))', {"__args": []})))
    assert marks["review_status"] == "unreviewed" and marks["generated_by"] and marks["written_on"] and marks["source"]
    block = lambda q: text(render("besideBlock", {"__args": [{"types": TYPES, "kommuner": []}, q]}))
    assert "Vi har selv koblet «sjukeheim» til tjenester som heter noe annet. Koblingen er et utkast fra KI. Ikke validert" in block("sjukeheim")
    assert "Vi har selv koblet" not in block("sykehjem") and "Vi har selv koblet" not in block("barnehage")
    assert "De med flest av ordene dine i navnet står først" in block("barnehage")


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


def no_hits(q, near=None, where="alt"):
    """Supply the names synchronously in the view runner. No other word is searched for (issue #1007)."""
    types = TYPES + [{"label": "Tillatelse til utvidet overtid", "legal_basis": [{"document_short_title": "Arbeidsmiljøloven – aml"}]}]
    ministries = [{"ministry": "Kunnskapsdepartementet"}, {"ministry": "Finansdepartementet"}]
    draw = """((where, q, near, types, ministries) => {
      globalThis.spellingHint = (where, asked) => spellingLinks(where, asked, types, ministries);
      return noHits(where, q, [], near);
    })"""
    return render(draw, {"__args": [where, q, near, types, ministries]})


@needs_node
@pytest.mark.parametrize("q, word", [
    ("sosialhjelpp", "sosialhjelp"), ("sosialjelp", "sosialhjelp"), ("skjenkebeviling", "skjenkebevilling"),
    ("kunskapsdepartementet", "kunnskapsdepartementet"), ("finansdepartmentet", "finansdepartementet"), ("arbeidsmiljølven", "arbeidsmiljøloven"),
    ("sosialhjepl", "sosialhjelp"), ("Skolx", "skole"),
])
def test_a_misspelling_offers_one_link_to_try_the_word(q, word):
    node = no_hits(q)
    assert f"Mente du «{word}»?" in text(node)
    assert [a["attrs"]["href"] for a in find(node, "a") if a["attrs"]["href"].startswith("#search/")] == ["#search/alt/" + quote(word)]


@needs_node
@pytest.mark.parametrize("q", ["jernbane", "xyzzy", "skol", "skole", "sosialjelpp", "arbeidsmiljølven § 1"])
def test_no_spelling_for_a_distant_short_or_known_word_or_a_citation(q):
    assert "Mente du" not in text(no_hits(q))


@needs_node
def test_a_hit_above_rules_out_a_spelling_link():
    assert "Mente du" not in text(no_hits("sosialjelp", near={}))


@needs_node
def test_the_same_suggestion_appears_once_and_keeps_the_chosen_search():
    node = no_hits("sosialjelp sosialhjelpp", where="section")
    assert [a["attrs"]["href"] for a in find(node, "a")].count("#search/section/sosialhjelp") == 1


@needs_chrome
def test_a_retry_offers_a_spelling_only_if_every_search_came_back_empty(tmp_path):
    """Fail one group on each visit, then press the page's retry button. Only the last retry finds a hit."""
    reader = """<script>
    const group = location.search.slice(1);
    let first = true;
    async function api(path, params = {}) {
      const part = path === "/search" ? params.in : path.slice(1);
      if (first && part === group) { first = false; throw Object.assign(new Error(), { failed: true }); }
      const data = part === "service-types" ? [{ label: "Økonomisk stønad (sosialhjelp)" }]
        : part === "outside_text" && part === group ? [{ id: "outside_text:law:2001-01-01-1:vedlegg-1", document_id: "law:2001-01-01-1",
            document_title: "Prøveloven", title: "Vedlegg 1", headings_above: [] }] : [];
      return { data, build: {}, provenance: [], caveats: [], caveats_nb: [], caveats_nb_short: [], page: { next_after: null } };
    }
    </script>"""
    run = """<!doctype html><meta charset="utf-8"><pre id="out"></pre><script>
    (async () => {
      const out = {};
      for (const group of ["service-types", "document", "outside_text"]) {
        const frame = document.createElement("iframe");
        frame.src = "index.html?" + group + "#search/alt/sosialhjelpp";
        await new Promise(done => { frame.onload = done; document.body.append(frame); });
        const at = s => frame.contentDocument.querySelector(s);
        const state = () => [at(".notfetched") && "failed", at('.nohits a[href="#search/alt/sosialhjelp"]') && "spelling", at("#funn-utenfor") && "hit"].filter(Boolean);
        const before = state();
        at(".notfetched button").click();
        await new Promise(done => setTimeout(done, 0));
        out[group] = [before, state()];
        frame.remove();
      }
      document.getElementById("out").textContent = JSON.stringify(out);
    })();
    </script>"""
    seen = _in_chrome(tmp_path, reader, run)
    assert seen["service-types"] == seen["document"] == [["failed"], ["spelling"]]
    assert seen["outside_text"] == [["failed"], ["hit"]]


@needs_node
def test_a_hit_outside_the_sections_says_in_which_law_and_under_which_headings_it_stands():
    """Issue #619: an annex, an EU act or remarks. The hits have a list of their own, with a heading that says what they are."""
    hit = {"id": "outside_text:forskrift:2001-02-03-4:vedlegg-1", "document_id": "forskrift:2001-02-03-4", "document_title": "Forskrift om prøving", "document_short_title": None, "title": "Del A",
           "headings_above": ["Vedlegg 1", "Satser"], "part": 1, "snippet": "Gebyr for [prøving]", "document_in_force_state": "in_force", "document_in_force_decree": None}
    drawn = render("outsideHits", {"data": [hit]})
    words = text(drawn)
    assert "1 treff utenfor paragrafene" in words and "Gebyr for prøving" in words and "Står i Forskrift om prøving › Vedlegg 1 › Satser" in words
    assert [a["attrs"]["href"] for a in find(drawn, "a")] == ["#section/" + quote(hit["id"], safe=""), "#document/" + quote(hit["document_id"], safe="")]
    assert "Vis 2 til" in text(render("outsideHits", {"data": [{**hit, "id": f"{hit['id']}-{n}"} for n in range(7)]})) and render("outsideHits", {"data": []}) is None
    # Without hits anywhere the page says what was searched; it says that the annexes were not only when the build could not search them.
    assert "ikke med i dette søket" not in text(render("noHits", {"__args": ["section", "xyzzy", [], None]}))
    assert "Vedlegg og annen tekst utenfor paragrafene er ikke med i dette søket." in text(render("noHits", {"__args": ["section", "xyzzy", [], None, True]}))


@needs_chrome
def test_services_that_could_not_be_fetched_are_told_as_that_and_a_new_try_shows_them(used):  # noqa: F811
    assert "Vi fikk ikke hentet tjenestene og kommunene akkurat nå." in used["beside"] and "treff i paragrafene" in used["beside"]
    assert used["besideAgain"].startswith("Tjenester") and "Prøving for barn" in used["besideAgain"]
    assert used["cited"] is False   # a citation has said which section it wants


def test_lovdata_is_named_as_the_source_of_the_word_hits_and_not_of_the_services():
    assert "near || names || forms ? openableSources(body.provenance) : null" in FRONT
