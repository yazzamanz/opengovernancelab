"""One question to SSB for each table, and no more than SSB's 30 a minute (issue #951). No network: SSB is a fake that answers what it is asked."""

from __future__ import annotations

import json
import re
from itertools import product
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from public_services.http import Refused, SourceError
from ssb_pxweb import __main__ as entry
from ssb_pxweb import pxweb, together

YEARS = [str(year) for year in range(1960, 2041)]
ELSE = ["zz1", "zz2"]   # codes nobody names, so that ``*`` gives more than what is asked for by name
AT = "2026-12-27T12:00:00Z"


def _axes() -> dict[tuple[str, str], list[str]]:
    """The codes of every variable of every table, in the table's own order, which is not the order the connector names them in."""
    named: dict[tuple[str, str], set[str]] = {}
    for table, selection in together.wanted():
        for variable, codes in selection.items():
            named.setdefault((table, variable), set()).update(() if together._expression(codes) else together._named(codes))
    return {key: YEARS if key[1] == "Tid" else sorted({*codes, *ELSE, *(("0301", "EAK", "EAKUO", "0") if "egion" in key[1] else ())}, reverse=True) for key, codes in named.items()}


AXES = _axes()


class Ssb:
    """Answers as SSB does: the variables in the table's order, named codes in the order they are named, and the others in the table's. A figure depends on nothing but its cell."""

    def __init__(self, fails=lambda table, asked: None):
        self.asked: list[str] = []
        self.fails = fails

    def __call__(self, url: str):
        self.asked.append(url)
        if "/klass/" in url:
            return {"codes": [{"code": "0301", "name": "Oslo", "validFromInRequestedRange": "1838-01-01"}], "codeChanges": []}
        parsed = urlparse(url)
        table = parsed.path.split("/tables/")[1].split("/")[0]
        asked = {name[len("valueCodes["):-1]: value[0] for name, value in parse_qs(parsed.query).items() if name.startswith("valueCodes[")}
        if error := self.fails(table, asked):
            raise error
        axes = {}
        for variable, text in sorted(asked.items(), reverse=True):
            there = AXES[(table, variable)]
            if text.startswith("top("):
                axes[variable] = there[-int(text[4:-1]):]
            elif text.startswith("from("):
                axes[variable] = [code for code in there if code >= text[5:-1]]
            else:
                axes[variable] = there if text == "*" else text.split(",")
        cells = list(product(*axes.values()))
        seeds = [sum(ord(letter) * (n + 1) for n, letter in enumerate("|".join(cell))) for cell in cells]
        return {"class": "dataset", "label": f"{table}: prøve", "updated": AT, "id": list(axes), "size": [len(codes) for codes in axes.values()],
                "value": [None if seed % 7 == 0 else seed for seed in seeds], "status": {str(n): ":" for n, seed in enumerate(seeds) if seed % 7 == 0},
                "dimension": {name: {"label": name, "category": {"index": {code: n for n, code in enumerate(codes)}, "label": {code: f"navn {code}" for code in codes},
                                                                     **({"unit": {code: {"base": "GWh", "decimals": 0} for code in codes}} if name == "ContentsCode" else {})}} for name, codes in axes.items()}}


def test_every_question_gets_the_answer_ssb_gives_it_alone():
    ssb, alone = Ssb(), Ssb()
    ask = together.Together(ask=ssb)
    addresses = [pxweb.data_url(table, selection) for table, selection in together.wanted()]
    for url in addresses:
        assert ask(url) == alone(url), url
        assert list(ask(url)["dimension"]) == list(alone(url)["dimension"])
    assert len(set(ssb.asked)) == len(ssb.asked), "nothing is asked for twice"
    alike = {(table, frozenset(selection)) for table, selection in together.wanted()}
    assert len(alike) <= len(ssb.asked) <= len(alike) + 4 and len(ssb.asked) < 0.6 * len(addresses), "one question for a table, but for the few that would be too large"
    assert all(len(url) <= together.LONGEST_ADDRESS for url in ssb.asked)


@pytest.mark.parametrize("run", [
    lambda out, get: entry.run_service_users(out, "2026-01-01", AT, get), lambda out, get: entry.run_accounts(out, "2026-01-01", AT, get),
    lambda out, get: entry.run_duty_indicators(out, "2026-01-01", AT, get), lambda out, get: entry.run_function_totals(out, AT, get),
])
def test_what_a_command_asks_for_is_in_the_list_of_what_is_wanted(tmp_path: Path, run):
    """Else it would be asked by itself without anybody seeing it."""
    ssb = Ssb()
    run(tmp_path, ssb)
    listed = {pxweb.data_url(table, selection) for table, selection in together.wanted()}
    asked = [url for url in ssb.asked if url.startswith(pxweb.BASE)]
    assert asked and [url for url in asked if url not in listed] == []


def test_what_the_states_services_ask_for_is_in_the_list_too():
    ssb = Ssb()
    for read in (entry.state_services.series, entry.state_services.staff, entry.country_figures.read, entry.simulation.figures, entry.service_use.read):
        read(AT, ssb)
    for read in (entry.state_services.ages, entry.simulation.ages):   # these stop at the first missing figure, and the fake has some in every table
        def whole(url):
            answer = ssb(url)
            return {**answer, "value": [1] * len(answer["value"]), "dimension": {**answer["dimension"], "Alder": {"category": {"index": {str(n): n for n in range(answer["size"][answer["id"].index("Alder")])}}}}}
        read(AT, whole)
    listed = {pxweb.data_url(table, selection) for table, selection in together.wanted()}
    assert len(ssb.asked) > 100 and [url for url in ssb.asked if url not in listed] == []


FIRST, SECOND = {"NACE": ["a"], "Tid": "top(2)"}, {"NACE": ["b"], "Tid": "top(3)"}
URLS = [pxweb.data_url("09174", FIRST), pxweb.data_url("09174", SECOND)]


@pytest.fixture
def two(monkeypatch):
    monkeypatch.setitem(AXES, ("09174", "NACE"), ["b", "a"])
    return [("09174", FIRST), ("09174", SECOND)]


def test_a_code_ssb_has_taken_away_spoils_only_its_own_figure(two, capsys):
    ssb = Ssb(lambda table, asked: SourceError("HTTP 400") if "a" in asked["NACE"] else None)
    ask = together.Together(questions=two, ask=ssb)
    with pytest.raises(SourceError, match="HTTP 400"):
        ask(URLS[0])
    assert ask(URLS[1]) == Ssb()(URLS[1])
    assert len(ssb.asked) == 3, "the joined question is not put again when SSB did not take it"
    assert "table 09174: the joined question was not answered" in capsys.readouterr().out


def test_a_refusal_is_not_asked_around(two):
    ssb = Ssb(lambda table, asked: Refused("HTTP 403"))
    with pytest.raises(Refused):
        together.Together(questions=two, ask=ssb)(URLS[0])
    assert len(ssb.asked) == 1


def test_a_code_that_is_missing_in_the_joined_answer_is_never_taken_for_another(two):
    def lacks(url):
        answer = Ssb()(url)
        return part_without_a(answer) if "a%2Cb" in url else answer

    def part_without_a(answer):
        return together.part(answer, {"NACE": ["b"], "Tid": "*"})
    assert together.Together(questions=two, ask=lacks)(URLS[0]) == Ssb()(URLS[0])


def test_the_commands_of_one_build_share_the_answers_for_an_hour_and_no_longer(two, tmp_path: Path):
    now = [1000.0]

    def command():
        ssb = Ssb()
        together.Together(tmp_path, two, ssb, lambda: now[0])(URLS[0])
        return len(ssb.asked)
    assert command() == 1 and command() == 0
    now[0] += together.LONGEST_SHARED + 1
    assert command() == 1


def test_no_more_than_ssbs_limit_is_asked_in_any_minute_also_across_commands(tmp_path: Path):
    now, asked = [1000.0], []

    def sleep(seconds):
        assert seconds > 0
        now[0] += seconds
    for _ in range(4):   # four commands, one after another
        pace = together.Pace(tmp_path, lambda: now[0], sleep)
        for _ in range(25):
            pace()
            asked.append(now[0])
            now[0] += 0.3
    assert all(sum(at - 60 < other <= at for other in asked) <= 30 for at in asked)
    assert asked[-1] - asked[0] < 4 * 61, "and it does not wait longer than it must"


def test_the_build_script_gives_all_six_commands_one_empty_folder_and_one_time():
    script = (Path(__file__).resolve().parents[1] / "scripts" / "netlify_build.sh").read_text("utf-8")
    commands = re.findall(r"-m ssb_pxweb .*", script)
    assert len(commands) == 2 and all('--shared "$SSBSHARED" --retrieved-at "$SSBASKED"' in command for command in commands)
    ask = script[script.index("ask_ssb() {"):script.index("beside ssb ask_ssb")]
    assert ask.index('rm -rf "$SSBSHARED"') < ask.index("SSBASKED=$(date") < ask.index("ssb_once accounts") < ask.index("ssb_once population") < ask.index("state-services")


def test_every_try_at_a_table_is_counted_and_klass_is_not(monkeypatch):
    from public_services import http
    counted = []

    class Answer:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *_): return False
        def read(self): return b"{}" if len(counted) != 1 else b"not json"
    monkeypatch.setattr(http, "_default_opener", lambda request, timeout: Answer())
    monkeypatch.setattr(http.get_json, "__defaults__", tuple((lambda s: None) if callable(d) and getattr(d, "__name__", "") == "sleep" else (lambda r, t: Answer()) if callable(d) else d for d in http.get_json.__defaults__))
    pxweb.ask("https://data.ssb.no/api/klass/v1/classifications/131/codesAt.json", lambda: counted.append(1))
    assert counted == []
    pxweb.ask(pxweb.data_url("12364", {}), lambda: counted.append(1))
    assert len(counted) == 2
