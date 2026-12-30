"""A file of /tvilling/ that is asked for and never answered (issue #1361): the page asks once more, and then goes on without it."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
CODE = (SRC / "grunn.js").read_text("utf-8")
ASK = CODE[CODE.index("const GIVEUP = 8000") : CODE.index("const $ = (i) =>")].replace("GIVEUP = 8000", "GIVEUP = 160")
# What the net does with each time a file is asked for: "never", "no" (404), "cut" (some of it, then nothing), "slow" (a piece now and then), "ok"
NET = """
let asked = [], said = [];
const $ = () => ({ set textContent(t) { said.push(t); } }), wait = (ms) => new Promise((r) => setTimeout(r, ms));
globalThis.fetch = (name, { signal }) => {
  const how = PLAN[name][asked.filter((n) => n === name).length] || "never";
  asked.push(name);
  const gone = new Promise((_, no) => signal.addEventListener("abort", () => no(signal.reason)));
  if (how === "never") return gone;
  if (how === "down") return Promise.reject(new TypeError("no net"));
  const bytes = [...'{"a": 1}'].map((c) => new TextEncoder().encode(c));
  let i = 0;
  const read = async () => {
    if (how === "cut" && i === 3) return gone;
    if (how === "slow") await wait(60);
    return i < bytes.length ? { value: bytes[i++] } : { done: true };
  };
  return Promise.resolve({ ok: how !== "no", body: { getReader: () => ({ read }) } });
};
"""


def _run(plan: dict[str, list[str]], what: str):
    if not shutil.which("node"):
        pytest.skip("node is not here")
    done = run_node(f"const PLAN = {json.dumps(plan)};{NET}{ASK};(async () => {{ console.log(JSON.stringify(await ({what})())); process.exit(); }})();")
    assert done.returncode == 0, done.stderr[-900:]
    return json.loads(done.stdout)


GET = "askFile('f').then((v) => v.a, () => 'gone')"


@pytest.mark.parametrize("plan, got, times", [
    (["never", "never"], "gone", 2), (["never", "ok"], 1, 2), (["cut", "ok"], 1, 2), (["cut", "cut"], "gone", 2), (["down", "ok"], 1, 2), (["ok"], 1, 1), (["no", "ok"], "gone", 1),
])
def test_a_file_without_an_answer_is_asked_for_once_more_and_then_given_up(plan, got, times):
    assert _run({"f": plan}, f"async () => [await {GET}, asked.length]") == [got, times]


def test_a_file_the_build_has_not_made_is_told_apart_from_one_that_did_not_come():
    """The first is named in om.json, and says so where it is used. The second makes the page tell the reader to load it again."""
    assert _run({"f": ["no"], "g": ["never", "never"]}, "async () => [await askFile('f').catch((e) => !!e.answered), await askFile('g').catch((e) => !!e.answered)]") == [True, False]


def test_a_slow_line_that_still_brings_something_is_let_be():
    """Eight pieces, 60 ms apart, take three times as long as the page waits for nothing. And what comes of one file gives the others time: they share the line."""
    assert _run({"f": ["slow"]}, f"async () => [await {GET}, asked.length, said.length]") == [1, 1, 0]
    assert _run({"f": ["never", "ok"], "g": ["slow"]}, f"async () => {{ const f = {GET}; await askFile('g'); const n = asked.length; return [n, await f, asked.length]; }}") == [2, 1, 3]


def test_every_file_of_data_is_asked_for_that_way():
    bare = {p.name: re.findall(r"fetch\(([^,)]*)", p.read_text("utf-8")) for p in SRC.glob("*.js")}
    assert {n: found for n, found in bare.items() if found} == {"grunn.js": ["name"], "om.js": ['"/api/feedback"']}
    start = (SRC / "om.js").read_text("utf-8")
    for name in ("six", "om", "kom", "org", "data"):
        assert f'askFile("{name}.json"' in start
    assert "lost = true;" in start and "lost ||= !e?.answered" in start and "if (lost) sayLost();" in start, "and the reader is told"
    assert '"Noe av innholdet kom ikke fram. Last siden på nytt."' in (SRC / "pyramide.js").read_text("utf-8")
    assert "Promise.race([route().then(() => false)," in start and 'else if (late) toast("Noe er fortsatt på vei. Det vises når det kommer.");' in start, "what is still coming is not called lost"
