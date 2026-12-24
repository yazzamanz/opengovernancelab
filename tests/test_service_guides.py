"""What a service is, in Helsedirektoratet's own words (issue #454): the connector, the build, the answer and the page. No network."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import test_publish
from helsedirektoratet import guides
from helsedirektoratet.__main__ import GUIDES_FILE, GUIDES_MANIFEST_FILE, Fetcher, SourceError, run_guides
from helsedirektoratet.commentaries import NotAllowed
from ogl_ontology.services import read_drafts
from ogl_publish.api import Api
from ogl_publish.export import export
from ogl_publish.modeltext import Sources, check_draft
from ogl_publish.quoting import may_be_quoted
from ogl_publish.store import load
from test_publish import AI_DRAFT, AI_SAYS, LAW_SAYS, S1, SERVICE_TYPES, TYPE, TYPE_GONE, comment_record, get, make_build, with_drafts
from test_rundskriv_comments_portal import find, needs_node, render, text

PAGE = guides.PAGES[0]
GUIDE = guides.guide_address(PAGE)
SAID = "Formålet med tjenesten er å hjelpe den enkelte til å prøve noe nytt sammen med andre."
ON_THE_LAW = "Prøving er en måte å finne ut av noe på for den som har behov for hjelp."
MARKUP = f"""<nav aria-label="Brødsmulesti"><nav aria-label="brødsmuler"><ol><li><a href="https://www.helsedirektoratet.no/veiledere">Veiledere</a></li>
<li><a href="{GUIDE}">Veileder om  prøving</a></li><li><a href="{GUIDE}/x">Kapittel</a></li></ol></nav></nav>
<h1 class="h2">Prøving</h1><div class="meny">Ikke tekst</div>
<div class="t-body-text"> <div><p>{SAID}</p></div><blockquote>Andres ord, som ikke er direktoratets egne.</blockquote><p><strong>Krav:</strong></p><ul><li>dato</li>
<li>timer</li></ul><script>var x = 1;</script></div><p>Etter teksten.</p><span class="b-page-meta__text">
 Siste faglige endring: 27. juni 2018 </span>"""


# --- the connector -------------------------------------------------------------------------------------------------------

def test_a_page_gives_its_running_text_its_guides_own_title_and_its_own_date():
    page = guides.read_page(MARKUP, PAGE)
    assert page["text"].split("\n") == [SAID, "Krav:", "dato", "timer"]   # not the menu, not what is set out as a quotation, nothing after the text
    assert (page["guide_title"], page["guide_url"], page["page_title"], page["page_url"], page["last_changed"]) == ("Veileder om prøving", GUIDE, "Prøving", PAGE, "2018-06-27")
    assert guides.read_page(MARKUP.replace("Siste faglige endring", "Endret"), PAGE)["last_changed"] is None


@pytest.mark.parametrize("change", [("t-body-text", "tekst"), (f'<a href="{GUIDE}">', '<a href="/annet">'), ("<h1", "<h2")])
def test_a_page_of_another_shape_is_not_read(change):
    assert guides.read_page(MARKUP.replace(*change), PAGE) is None


def test_only_the_pages_the_reader_is_written_for_may_be_asked_for():
    for address in (GUIDE, PAGE + "/", PAGE + "?x", "https://www.helsedirektoratet.no/veiledere/noe-annet", "https://lovdata.no/lov/2001-01-01-1"):
        with pytest.raises(NotAllowed):
            guides.allowed(address)
    assert all(p.startswith("https://www.helsedirektoratet.no/veiledere/") for p in guides.PAGES) and len(set(guides.PAGES)) == len(guides.PAGES)


def test_every_guide_page_a_description_quotes_is_one_the_connector_reads_and_the_other_way_round():
    quoted = [p for e in read_drafts(Path(__file__).resolve().parents[1] / "core/publish/drafts/service_types.jsonl")["descriptions"].values() if e["source_type"] == "public_body" for p in e["passages"]]
    assert {p["page"] for p in quoted if "/veiledere/" in p["page"]} == set(guides.PAGES)
    assert all(may_be_quoted(q) for p in quoted for q in p["quotes"])


def test_a_page_that_cannot_be_read_takes_no_other_page_with_it(tmp_path):
    waits, answers = [], {PAGE: (200, MARKUP), guides.PAGES[1]: (404, ""), guides.PAGES[2]: (500, ""), guides.PAGES[3]: (200, "<p>Noe annet</p>")}
    http = lambda a: answers.get(a) or (200, MARKUP.replace(GUIDE, guides.guide_address(a)))
    manifest = run_guides(tmp_path / "out", tmp_path / "cache", Fetcher(tmp_path / "cache", http=http, sleep=waits.append, allow=guides.allowed), "2026-12-23T04:00:00Z")
    assert not manifest["ok"] and set(manifest["not_read"]) == set(guides.PAGES[1:4]) and manifest["records"] == 2 and waits == [3.0] * 4
    records = [json.loads(line) for line in (tmp_path / "out" / GUIDES_FILE).read_text("utf-8").splitlines()]
    assert [r["page_url"] for r in records] == [PAGE, guides.PAGES[4]] and records[0]["provenance"]["retrieved_at"] == "2026-12-23T04:00:00Z"
    assert json.loads((tmp_path / "out" / GUIDES_MANIFEST_FILE).read_text("utf-8"))["licence"].startswith("NLOD")


def test_when_no_page_can_be_read_nothing_is_written(tmp_path):
    with pytest.raises(SourceError, match="no guide page"):
        run_guides(tmp_path / "out", tmp_path / "cache", Fetcher(tmp_path / "cache", http=lambda a: (503, ""), sleep=lambda s: None, allow=guides.allowed))
    assert not (tmp_path / "out").exists()


# --- the build and the answer ---------------------------------------------------------------------------------------------

def says(page: str = PAGE, quotes: tuple[str, ...] = (SAID,), otherwise: dict = LAW_SAYS, **more) -> dict:
    return {"source_type": "public_body", "passages": [{"page": page, "quotes": list(quotes)}], "otherwise": otherwise, **more}


@pytest.fixture
def described(monkeypatch):
    """The small build's first service type with this description; its second one has a text a model wrote."""
    def use(description: dict, gone: dict = AI_SAYS, pages: bool = True):
        record = {**guides.read_page(MARKUP, PAGE), "provenance": {"page_url": PAGE, "retrieved_at": "2026-12-23T04:00:00Z"}}
        monkeypatch.setattr(test_publish, "GUIDE_PAGES", [record] if pages else [])
        monkeypatch.setattr(test_publish, "SERVICE_TYPES", [dict(SERVICE_TYPES[0], description=description), dict(SERVICE_TYPES[1], description=gone)])
    return use


def answer(build, tmp_path: Path, name: str = TYPE) -> dict:
    assert not [c for c in build.checks if not c["passed"]]
    return get(Api(load(build.write(tmp_path / "builds"), tmp_path / "served")), f"/v1/service-types/{name}")


def test_the_directorates_words_stand_with_its_name_document_date_and_address(tmp_path, described):
    described(says())
    body = answer(make_build(tmp_path), tmp_path)
    d = body["data"]["description"]
    assert d["source_type"] == "public_body" and d["generated_by"] is None and d["mark"] is None and d["below"] is None and d["left_out"] == []
    assert d["passages"] == [{"text": SAID, "sections": [], "source": {"input": "helsedirektoratet_guides", "issuer": "Helsedirektoratet", "document_title": "Veileder om prøving",
                                                                    "page_title": "Prøving", "url": PAGE, "last_changed": "2018-06-27"}}]
    (source,) = [p for p in body["provenance"] if p["source"] == "helsedirektoratet"]   # and not the comments, which nothing here quotes
    assert source["input"] == "helsedirektoratet_guides" and source["licence_verified"] is False and source["attribution"] == "Kilde: Helsedirektoratet"
    assert source["reuse_basis"].startswith("åndsverkloven § 14 første ledd; offentleglova § 7")


def test_a_comment_to_a_section_is_quoted_with_the_section_it_is_to(tmp_path, described, monkeypatch):
    comment = comment_record(S1, "Bestemmelsen trådte i kraft i 2001. " + ON_THE_LAW)
    monkeypatch.setattr(test_publish, "COMMENTS", [comment])
    described(says(comment["section_url"], (ON_THE_LAW,)), pages=False)
    body = answer(make_build(tmp_path), tmp_path)
    (passage,) = body["data"]["description"]["passages"]
    assert passage["text"] == ON_THE_LAW and [s["section_id"] for s in passage["sections"]] == [S1] and passage["source"]["document_title"] == "Prøveloven med kommentarer"
    assert [p["input"] for p in body["provenance"] if p["source"] == "helsedirektoratet"] == ["helsedirektoratet_commentaries"]


@pytest.mark.parametrize(("description", "pages", "reason"), [
    (says(quotes=("Formålet med tjenesten er noe helt annet enn det som står på siden i dag.",)), True, "quote_not_on_page"),
    (says(quotes=(SAID, "Dette er en setning som ikke lenger står på siden til direktoratet.")), True, "quote_not_on_page"),   # half of what was picked is not shown
    (says(quotes=("Krav:",)), True, "not_to_be_quoted"),
    (says(), False, "page_not_read"),
])
def test_a_quote_that_is_not_on_the_page_as_read_gives_the_text_there_was_without_it(tmp_path, described, description, pages, reason):
    described(description, pages=pages)
    build = make_build(tmp_path)
    body = answer(build, tmp_path)
    d = body["data"]["description"]
    assert d["source_type"] == "law" and [p["text"] for p in d["passages"]] == ["Loven skal sikre prøving."] and d["left_out"] == [{"ref": PAGE, "reason": reason}]
    assert not [p for p in body["provenance"] if p["source"] == "helsedirektoratet"]
    assert build.notes["services"]["descriptions"]["left_out"] == [[TYPE, PAGE, reason]] and build.notes["services"]["descriptions"]["from_a_public_body"] == []


def test_a_models_text_under_the_directorates_words_is_a_text_of_its_own_with_its_own_mark(tmp_path, described):
    described(LAW_SAYS, says(otherwise=AI_SAYS, below=True))
    d = answer(with_drafts(tmp_path, AI_DRAFT), tmp_path, TYPE_GONE)["data"]["description"]
    assert [p["text"] for p in d["passages"]] == [SAID] and d["generated_by"] is None and d["mark"] is None
    assert d["below"]["source_type"] == "model" and d["below"]["mark"].startswith("Skrevet av KI (") and d["below"]["generated_by"]
    assert [p["text"] for p in d["below"]["passages"]] == [c["text"] for c in AI_DRAFT["claims"]]


def test_without_below_a_model_wrote_nothing_that_is_shown(tmp_path, described):
    described(LAW_SAYS, says(otherwise=AI_SAYS))
    d = answer(with_drafts(tmp_path, AI_DRAFT), tmp_path, TYPE_GONE)["data"]["description"]
    assert d["model_text_id"] is None and d["below"] is None and [p["text"] for p in d["passages"]] == [SAID]


def test_the_committed_bpa_text_states_the_exception_with_its_ledd_and_passes_the_gate():
    """The gate refuses a draft whole when a section in its words cannot be read, and the page then shows no text by AI: "(§ 2-1d andre ledd)" with no law named was so."""
    acts = {"law:1999-07-02-63": ("Lov om pasient- og brukerrettigheter (pasient- og brukerrettighetsloven)", "Pasient- og brukerrettighetsloven", "2-1d"),
            "law:2011-06-24-30": ("Lov om kommunale helse- og omsorgstjenester m.m. (helse- og omsorgstjenesteloven)", "Helse- og omsorgstjenesteloven", "3-8")}
    documents = [{"id": k, "kind": "law", "lov_id": k[4:], "title": t, "short_title": s, "in_force_state": "in_force", "date_in_force_raw": "2012-01-01"} for k, (t, s, _) in acts.items()]
    sections = [{"id": f"section:{k[4:]}:x", "document_id": k, "number": n, "ordinal": 1, "ledd": 4, "status": "in_force", "text": "Teksten."} for k, (_, _, n) in acts.items()]
    file = Path(test_publish.__file__).resolve().parents[1] / "core/ontology/ogl_ontology/services/data/service_type_model_drafts.jsonl"
    (draft,) = [d for d in map(json.loads, file.read_text("utf-8").splitlines()) if d["id"] == "description-brukerstyrt-personlig-assistanse"]
    row, reasons = check_draft(draft, Sources.of(documents, sections))
    assert row and not reasons
    assert "om natten" in draft["claims"][-1]["text"] and "andre ledd" in draft["claims"][-1]["text"] and draft["claims"][-1]["citations"] == [{"citation": "LOV-1999-07-02-63 § 2-1d andre ledd"}]


# --- the page ------------------------------------------------------------------------------------------------------------

@needs_node
def test_the_page_tells_the_directorates_words_from_ais(tmp_path, described):
    described(LAW_SAYS, says(otherwise=AI_SAYS, below=True))
    body = answer(with_drafts(tmp_path, AI_DRAFT), tmp_path, TYPE_GONE)
    shown = render("typeDescription", body["data"]["description"])
    (box,) = find(shown, "blockquote")
    assert box["attrs"]["cite"] == PAGE and text(box).startswith(SAID) and "Helsedirektoratet: Veileder om prøving" in text(box) and "«Prøving», sist endret 27.6.2018." in text(box)
    assert PAGE in [a["attrs"].get("href") for a in find(box, "a")]
    assert "Ikke validert" not in text(box) and "KI" not in text(box)
    after = text(shown).split(text(box))[1]
    assert AI_DRAFT["claims"][0]["text"] in after and "Skrevet av KI (" in after and "Ikke validert." in after
    before_ai = after.split(AI_DRAFT["claims"][0]["text"])[0]   # the mark stands between the quote and AI's words
    assert "ingen fagperson har kontrollert valget" in before_ai and "Skrevet av KI (" in before_ai
    assert not find(box, "strong")
    two = dict(body["data"]["description"], passages=body["data"]["description"]["passages"] * 2)
    assert [text(s) for s in find(render("typeDescription", two), "strong")] == ["Prøving"] * 2   # each of two quotes says what it is about


def test_the_static_export_gives_the_same_description_as_the_api(tmp_path, described):
    described(says())
    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    rows = {t["id"]: t["description"] for t in json.loads((tmp_path / "dist" / "data" / "service_types.json").read_text("utf-8"))}
    assert rows[TYPE] == get(Api(database), f"/v1/service-types/{TYPE}")["data"]["description"] and rows[TYPE]["passages"][0]["source"]["url"] == PAGE


@needs_node
def test_a_page_names_the_directorate_as_source_only_when_it_quotes_it(tmp_path, described):
    described(says(), LAW_SAYS)
    api = Api(load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served"))
    for name, there in ((TYPE, True), (TYPE_GONE, False)):
        kept = json.loads(text(render("(body => el('p', {}, JSON.stringify(quotedOnly(body))))", get(api, f"/v1/service-types/{name}"))))
        assert any(p["source"] == "helsedirektoratet" for p in kept["provenance"]) is there and len(kept["provenance"]) > 1
