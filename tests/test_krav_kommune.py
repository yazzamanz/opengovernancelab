"""«Krav fra staten» with one kommune locked (issue #1356): the kommune's own grant and the ministry's changes to it, and its economy in KOSTRA,
each with its source, and what the data lacks said as missing. The export gives the page the changes; the page reckons nothing. No network."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from node_script import run_node
from ogl_publish.steps.stategrants import CHANGES
from ogl_publish.tvilling.topics import grant_of

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "tvilling" / "src"
SOURCE = json.loads((ROOT / "core/publish/sources/state_grant.json").read_text("utf-8"))


def _krav() -> str:
    return (SRC / "krav.js").read_text("utf-8")


def _between(start: str, end: str) -> str:
    code = _krav()
    at = code.index(start)
    return code[at: code.index(end, at)]


# --- the export

def test_the_grant_gives_the_ministrys_changes_in_their_order_and_the_annex():
    row = dict(zip(SOURCE["columns"], SOURCE["kommuner"][1], strict=True))  # Eigersund
    grants = {**SOURCE["about"], **row}
    g = grant_of({"state_grants": grants})
    assert g[:4] == [row["rammetilskudd"], row["change"], row["per_resident"], SOURCE["about"]["page_url"]], "the four places the page read before stay as they were"
    assert g[4] == [row[name] for name in CHANGES] and sum(g[4]) == row["change"]
    assert g[5] == SOURCE["about"]["annex_url"]


def test_a_build_without_the_annex_gives_the_page_no_figure():
    assert grant_of({"state_grants": None}) == [None] * 6


def test_the_page_is_given_the_words_of_the_changes_once():
    code = (ROOT / "core/publish/ogl_publish/tvilling/topics.py").read_text("utf-8")
    assert '"gk": list(CHANGES.values())' in code
    assert "kr" not in "".join(CHANGES).lower(), "the words are the fields' names in the order of the amounts"


# --- the page

def _run(script: str) -> Any:
    if not shutil.which("node"):
        pytest.skip("no node")
    done = run_node(script)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


# el() gives a tree; said() is its text, and links() every address with its words
STUBS = r"""
const el = (t, a, ...k) => ({ t, a: a || {}, k: k.flat(9).filter((x) => x != null && x !== false) }),
  said = (n) => (n == null ? "" : typeof n === "string" ? n : typeof n === "number" ? String(n) : n.k ? n.k.map(said).join("") : ""),
  links = (n, L = []) => (n && n.k ? (n.t === "a" && L.push([n.a.href, said(n)]), n.k.forEach((x) => links(x, L)), L) : L),
  nf = (n, d) => String(d ? n.toFixed(d) : Math.round(n)),
  krn = (n) => Math.round(n) + " kr",
  up1 = (s) => s[0].toUpperCase() + s.slice(1),
  out = (u, w) => el("a", { href: u }, w + " ↗"),
  grantKr = (g) => (g?.[0] != null ? nf(g[0] / 1000) + " mill. kr" : null),
  grantChange = (g) => (g?.[1] == null ? "ikke oppgitt" : (g[1] > 0 ? "+" : "−") + krn(Math.abs(g[1]) * 1000)),
  strip = () => el("svg", {}),
  PLW = ["blant de laveste", "lavere enn de fleste", "omtrent som de fleste", "høyere enn de fleste", "blant de høyeste"],
  ECON1 = ["sparepenger", "driftsresultat", "gjeld"],
  KRH = { all: "Alle kommuner", some: "Kommuner som har slike saker" },
  KRNEW = ["Nytt krav", "Strengere krav"],
  ROBEKIS = "",
  rbOn = () => "9. oktober 2026",
  rbLink = () => out("https://robek", "Listen"),
  DATA = { money: { years: [2026, 2027] } },
  A = { id: "krav" },
  store = { lock: "1101" },
  isDesk = () => true,
  kravLit = () => false,
  kravPick = () => {},
  krMark = () => ["30. desember 2026", "modellen"],
  kib = (what, when, model) => el("small", {}, "[" + what + " " + when + ", " + model + ". Ikke validert]");
let KMD = null,
  KMX = {},
  asked = 0,
  drawn = 0,
  FAIL = false;
const FIG = { sparepenger: ["sparepenger", "Sparepenger", "Sparepenger (disposisjonsfond) av inntektene", 0, 0, "%", 1, "2025", "12143"],
    driftsresultat: ["driftsresultat", "Netto driftsresultat", "Netto driftsresultat av inntektene", 0, 0, "%", 1, "2025", "12143"],
    gjeld: ["gjeld", "Netto lånegjeld", "Netto lånegjeld av inntektene", 0, 0, "%", 1, "2025", "12143"] },
  fdef = (id) => FIG[id],
  f5 = (M, id) => M.f[id]?.[4] ?? null,
  fval = (id, v) => (v == null ? "–" : nf(v, 1) + " %"),
  kmOf = (c) => KMX[c] || null,
  deskDraw = () => drawn++,
  getKm = async (c) => {
    asked++;
    if (FAIL) throw Error("no");
    KMD = GIVEN.KMD;
    KMX[c] = GIVEN.M;
    return KMX[c];
  };
"""
CODE = _between("const KRKNO", "/* The same sum in short")
KMD = {"gk": list(CHANGES.values()),
       "f": {i: {"s": [None, None, [0, 0, 7.1, 0, 0]], "c": 11.7, "u": "https://data.ssb.no/{code}/" + i} for i in ("sparepenger", "driftsresultat", "gjeld")}}
UP = [{"reach": "Alle kommuner"}, {"reach": "Alle kommuner"}, {"reach": "Kommuner som har slike saker"}]
LK = {"code": "1101", "name": "Eigersund"}


def _draw(m: dict | None, *, fail: bool = False, twice: bool = False) -> dict[str, Any]:
    """The block as the page draws it: once while the figures are on their way, and again when they have come."""
    return _run(STUBS + CODE + """
const GIVEN = { KMD: %s, M: %s };
FAIL = %s;
const first = kravKom(%s, %s, 5);
%s
setTimeout(() => {
  const B = kravKom(%s, %s, 5);
  console.log(JSON.stringify({ first: said(first), text: said(B), links: links(B), asked, drawn }));
}, 10);""" % (json.dumps(KMD), json.dumps(m), "true" if fail else "false", json.dumps(LK), json.dumps(UP), "kravKom(%s, %s, 5);" % (json.dumps(LK), json.dumps(UP)) if twice else "",
              json.dumps(LK), json.dumps(UP)))


def _eigersund() -> dict[str, Any]:
    row = dict(zip(SOURCE["columns"], SOURCE["kommuner"][1], strict=True))
    g = grant_of({"state_grants": {**SOURCE["about"], **row}})
    return {"g": g, "rb": False, "z": 2, "f": {"sparepenger": [3, 3, [], 0, 18.6], "driftsresultat": [4, 4, [], 0, 4.8], "gjeld": [2, 2, [], 0, 84.4]}}


def test_the_kommunes_grant_its_changes_and_its_economy_each_with_the_source():
    got = _draw(_eigersund(), twice=True)
    assert got["first"] == "Henter tallene for Eigersund …" and got["asked"] == 1 and got["drawn"] == 1, "asked for once, and drawn again when it came"
    text = got["text"]
    for words in ("2 av de 3 nye eller strengere gjelder alle kommuner", "Eigersund har egne forskrifter etter 5 av lovene",
                  "Penger til Eigersund i 2027", "623 mill. kr", "Endret fra regjeringens forslag i oktober: +10237000 kr",
                  "Gratis SFO 12 timer på 4. trinn+3250000 kr", "Trekk for SFO ved private skoler−349000 kr", "Rettelse av feil i regjeringens forslag+33000 kr",
                  "ikke hva et krav koster", "Hva hvert av de nye kravene i lovene koster Eigersund, er ikke i dataene.",
                  "Sparepenger (disposisjonsfond) av inntektene: 18.6 %", "Høyere enn de fleste, midten er 7.1 %, landet 11.7 %. Tall for 2025.",
                  "Eigersund sto ikke på listen"):
        assert words in text, words
    assert "Ingen endring" not in text, "Eigersund has all seven"
    first = text.split("Penger til")[0]
    assert "[KI har lest lovene og talt kravene. Ingen har kontrollert det. 30. desember 2026, modellen. Ikke validert]" in first, "the counts rest on rows AI read"
    hrefs = dict(got["links"])
    assert hrefs[SOURCE["about"]["annex_url"]] == "Vedlegg 1 til rundskrivet ↗" and hrefs[SOURCE["about"]["page_url"]] == "Rundskrivet fra departementet ↗"
    assert [u for u, w in got["links"] if w == "SSB, tabell 12143 ↗"] == ["https://data.ssb.no/1101/" + i for i in ("sparepenger", "driftsresultat", "gjeld")]


def test_what_the_data_lacks_is_said_to_be_missing_and_a_change_of_nought_is_named():
    m = _eigersund()
    m["f"].pop("gjeld")
    m["rb"] = None
    m["g"][4][list(CHANGES).index("sfo_fourth_grade")] = 0
    text = _draw(m)["text"]
    assert "Netto lånegjeld av inntektene: ikke i dataene" in text and "SSB har ikke tallet for Eigersund." in text
    assert "Ingen endring for Eigersund: Gratis SFO 12 timer på 4. trinn." in text
    assert "ROBEK" not in text, "a register that was not read says nothing"
    none = _eigersund()
    none["g"] = grant_of({"state_grants": None})
    text = _draw(none)["text"]
    assert "Rammetilskuddet til Eigersund er ikke i dataene." in text and "mill. kr" not in text


def test_figures_that_did_not_come_are_said_not_to_have_come():
    got = _draw(None, fail=True)
    money = got["text"].split("Rommet")[0].split("Penger til")[1]
    assert "Tallene for Eigersund kom ikke fram" in money and "ikke i dataene" not in money and "Beløpene" not in money
    assert "Tallene for Eigersund kom ikke fram" in got["text"].split("Rommet")[1]


def test_the_block_stands_only_with_one_kommune_and_says_no_saving():
    code = _krav()
    assert "    ...(lk ? [kravKom(lk, up, ownN)] : [])," in code
    block = code[code.index("const KRKNO"): code.index("/* The same sum in short")]
    assert "spare" not in block.lower() and "besparelse" not in block.lower()
    assert "krn(Math.abs(v) * 1000)" in block, "amounts are the annex's own, in 1,000 kroner"
