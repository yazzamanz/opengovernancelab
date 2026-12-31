"""Changes on their way that are not decided (issue #636): from the publishers' pages to the topic's page. No network."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kommune_outlook import ahead
from kommune_outlook.common import SourceError
from ogl_ontology.groups.topics import load_topics
from ogl_publish import api
from ogl_publish.build import OPEN_DOCUMENTS, Input, sha256_of
from ogl_publish.steps import kommuneahead as step
from ogl_publish.store import load, open_readonly

from node_script import run_node
from test_rundskriv_comments_portal import needs_node
from test_topics import made

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
DAY = "2026-12-31T00:00:00Z"
POWER = "reservestrom-mobilnett"


def page(url: str) -> bytes:
    return ("<p>" + "</p> <p>".join(next(i for i in ahead.ITEMS if i.url == url).says) + "</p>").encode()


def test_an_item_is_given_out_only_when_all_its_words_stand_on_the_page():
    waits = []
    assert [r["id"] for r in ahead.read(page, waits.append)["rows"]] == [i.id for i in ahead.ITEMS] and waits == [5]
    changed = ahead.read(lambda url: page(url).replace(b"innen mars 2027", b"innen juni 2027"), waits.append)
    assert POWER not in [r["id"] for r in changed["rows"]] and "innen mars 2027" in changed["missed"][POWER]
    with pytest.raises(SourceError):
        ahead.read(lambda url: b"", waits.append)


def test_every_item_has_a_topic_the_pages_have_and_a_day_to_be_read_again():
    assert {i.topic for i in ahead.ITEMS} <= {t.id for t in load_topics()}
    assert ahead.document(ahead.read(page, lambda s: None), DAY)["ok"]


def built(folder: Path, read_at: str):
    build, path = made(folder), folder / "outlook_ahead.json"
    path.write_text(json.dumps(ahead.document(ahead.read(page, lambda s: None), read_at)), "utf-8")
    build.inputs.append(Input(name=step.INPUT, path=str(path), source=step.SOURCE, licence=None, licence_verified=False, reuse_basis=OPEN_DOCUMENTS, attribution="Kilde"))
    build.input_sha256[step.INPUT] = sha256_of(path)
    step.run(build, {})
    return build


def test_the_topics_carry_the_changes_and_old_news_is_left_out(tmp_path):
    with open_readonly(load(built(tmp_path / "a", DAY).write(tmp_path / "b"), tmp_path / "c")) as db:
        found = {t["id"]: t["ahead"] for t in api.topics_of(db)["topics"]}
    topics = {topic: [g["id"] for g in rows] for topic, rows in found.items()}
    assert all(g["link_class"] == "curated" and g["review_status"] == "unreviewed" for rows in found.values() for g in rows)
    assert topics["brann-og-beredskap"] == ["tilfluktssteder", POWER] and topics["vann-og-avfall"] == ["overvannsgebyr", "avlopsdirektiv"] and topics["skole"] == []
    late = built(tmp_path / "d", "2027-04-01T00:00:00Z").notes["kommune_ahead"]
    assert late["to_be_read_again"] == [POWER] and late["changes"] == 3


@needs_node
def test_the_page_leaves_an_item_out_after_its_day():
    code = (SRC / "topics.js").read_text("utf-8")
    part = code[code.index("  function aheadOf("):code.index("  // What others have done, from the ideas")]
    script = ("const el = (t, a, ...c) => c.flat(9).filter(Boolean).join(' '), outside = (u, w) => w + ' ' + u, day = d => d;\n" + part
              + f"const t = {{ ahead: {json.dumps(ahead.read(page, lambda s: None)['rows'])} }};\nconsole.log(JSON.stringify([aheadOf(t, '2027-03-31'), aheadOf(t, '2027-04-01'), aheadOf({{}})]));")
    on_the_day, after, none = json.loads(run_node(script).stdout)
    assert "innen mars 2027" in on_the_day and "innen mars 2027" not in after and "overvannsgebyr" in after and none is None
