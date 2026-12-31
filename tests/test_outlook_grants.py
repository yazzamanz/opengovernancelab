"""Money a kommune can apply for (issue #636): from the publishers' pages to the topic's page. No network."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kommune_outlook import grants
from kommune_outlook.common import SourceError
from ogl_ontology.groups.topics import load_topics
from ogl_publish.build import OPEN_DOCUMENTS, BuildFailed, Input, sha256_of
from ogl_publish.steps import kommunegrants as step
from ogl_publish.store import load, open_readonly
from ogl_publish import api

from node_script import run_node
from test_rundskriv_comments_portal import needs_node
from test_topics import made

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
DAY = "2026-12-31T00:00:00Z"
CLIMATE = "miljodirektoratet-klima-og-natursats"


def page(url: str) -> bytes:
    g = next(g for g in grants.GRANTS if g.url == url)
    return f"<title>{g.title}</title><script>var a = 'x';</script><p>{g.says}</p><p>{' '.join(g.money)}</p><p>{g.deadline.replace('.', '<b></b>.')}</p>".encode()


def test_a_scheme_is_given_out_only_when_all_its_words_stand_on_the_page():
    waits = []
    found = grants.read(page, waits.append)
    assert [r["id"] for r in found["rows"]] == [g.id for g in grants.GRANTS] and found["missed"] == {} and waits == [20, 20, 20]
    moved = grants.read(lambda url: page(url).replace(b"februar 2027", b"mars 2027"), waits.append)
    assert CLIMATE not in [r["id"] for r in moved["rows"]] and "Fristen for" in moved["missed"][CLIMATE]


def test_a_page_that_is_down_does_not_take_the_others_and_no_page_at_all_stops_the_source():
    def down(url: str) -> bytes:
        if "nve.no" in url:
            raise SourceError("down")
        return page(url)
    assert [r["id"] for r in grants.read(down, lambda s: None)["rows"]] == [CLIMATE]
    with pytest.raises(SourceError):
        grants.read(lambda url: b"", lambda s: None)


def test_every_scheme_has_one_deadline_and_a_topic_the_pages_have():
    assert {g.topic for g in grants.GRANTS} <= {t.id for t in load_topics()}
    assert grants.document(grants.read(page, lambda s: None), DAY)["ok"]
    assert all((g.ends_on is None) != (g.yearly is None) for g in grants.GRANTS)


def built(folder: Path, read_at: str = DAY, **change):
    whole = grants.document(grants.read(page, lambda s: None), read_at)
    whole["rows"] = [{**r, **change} for r in whole["rows"]]
    build = made(folder)
    path = folder / "outlook_grants.json"
    path.write_text(json.dumps(whole), "utf-8")
    build.inputs.append(Input(name=step.INPUT, path=str(path), source=step.SOURCE, licence=None, licence_verified=False, reuse_basis=OPEN_DOCUMENTS, attribution="Kilde"))
    build.input_sha256[step.INPUT] = sha256_of(path)
    step.run(build, {})
    return build


def test_the_topics_carry_the_schemes_and_one_that_is_over_is_left_out(tmp_path):
    with open_readonly(load(built(tmp_path / "a").write(tmp_path / "b"), tmp_path / "c")) as db:
        topics = {t["id"]: t["grants"] for t in api.topics_of(db)["topics"]}
    assert len(topics["brann-og-beredskap"]) == 4 and [g["ends_on"] for g in topics["klima-og-natur"]] == ["2027-02-15"] and topics["skole"] == []
    late = built(tmp_path / "d", "2027-02-16T00:00:00Z")
    assert late.notes["kommune_grants"]["deadline_over"] == [CLIMATE] and late.notes["kommune_grants"]["schemes"] == 4


def test_a_scheme_under_a_topic_nobody_has_stops_the_build(tmp_path):
    with pytest.raises(BuildFailed):
        build = built(tmp_path, topic="finnes-ikke")
        build.write(tmp_path / "b")


@needs_node
def test_the_page_leaves_a_scheme_out_after_its_day():
    code = (SRC / "topics.js").read_text("utf-8")
    part = code[code.index("  function grantsOf("):code.index("  // What others have done, from the ideas")]
    rows = [{**r, "read_on": DAY[:10]} for r in grants.read(page, lambda s: None)["rows"]]
    script = ("const el = (t, a, ...c) => c.flat(9).filter(Boolean).join(' '), outside = (u, w) => w + ' ' + u, day = d => d;\n" + part
              + f"const t = {{ grants: {json.dumps(rows)} }};\nconsole.log(JSON.stringify([grantsOf(t, '2027-02-15'), grantsOf(t, '2027-02-16'), grantsOf({{}}, '2027-02-16')]));")
    on_the_day, after, none = json.loads(run_node(script).stdout)
    assert "15. februar 2027" in on_the_day and "15. februar" not in after and "1. juli hvert år" in after and none is None
