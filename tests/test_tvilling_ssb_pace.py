"""SSB's limit of 30 questions a minute in the pack (issue #1292). The clock is a false one and nothing is asked over the network."""

from __future__ import annotations

from email.message import Message
from typing import Any
from urllib.error import HTTPError

import pytest

from tvilling_pack import web as web_module
from tvilling_pack.web import SourceError, Web

API = "https://data.ssb.no/api/pxwebapi/v2/tables/1/metadata"


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class Answers:
    """In the place of one question to SSB: each answer in turn and then the last for ever. A number is a status; with it, what ``Retry-After`` says."""

    def __init__(self, clock: Clock, *answers: Any) -> None:
        self.clock, self.answers, self.at = clock, list(answers), []

    def __call__(self, address: str, *_: Any) -> bytes:
        self.at.append(self.clock.now)
        said = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(said, bytes):
            return said
        status, after = said if isinstance(said, tuple) else (said, None)
        headers = Message()
        if after is not None:
            headers["Retry-After"] = after
        raise SourceError(f"status {status}") from HTTPError(address, status, "no", headers, None)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    clock = Clock()
    monkeypatch.setattr(web_module, "time", clock)
    monkeypatch.setattr(web_module, "SSB", web_module.Pacer(web_module.SSB_PAUSE))
    monkeypatch.setattr(web_module.asked, "fetch", lambda *_, **__: pytest.fail("SSB is not asked by the way that asks again by itself"))
    return clock


def answers(monkeypatch: pytest.MonkeyPatch, clock: Clock, *said: Any) -> Answers:
    once = Answers(clock, *said)
    monkeypatch.setattr(web_module, "_once", once)
    return once


def gaps(once: Answers) -> list[float]:
    return [round(b - a, 3) for a, b in zip(once.at, once.at[1:])]


def test_every_job_and_every_web_stands_in_one_line(monkeypatch: pytest.MonkeyPatch, clock: Clock):
    once = answers(monkeypatch, clock, b"{}")
    for number in range(40):
        Web().json(f"{API}?n={number}")
    Web().text("https://www.ssb.no/artikler/a")
    assert gaps(once) == [web_module.SSB_PAUSE] * 40 and max(sum(start <= at < start + 60 for at in once.at) for start in once.at) <= 30


@pytest.mark.parametrize(("after", "waited"), [("45", 45.0), ("600", 600.0), ("1", web_module.SSB_PAUSE), (None, 60.0), ("soon", 60.0)])
def test_a_429_is_answered_by_waiting_as_long_as_ssb_says(monkeypatch: pytest.MonkeyPatch, clock: Clock, after: str | None, waited: float):
    once = answers(monkeypatch, clock, (429, after), b"{}")
    assert Web().json(API) == {} and gaps(once) == [waited]


def test_a_source_that_goes_on_saying_429_is_given_up(monkeypatch: pytest.MonkeyPatch, clock: Clock):
    once = answers(monkeypatch, clock, (429, "20"))
    with pytest.raises(SourceError, match="429"):
        Web().json(API)
    assert gaps(once) == [20.0] * (web_module.SSB_REFUSALS - 1)


def test_the_next_question_waits_too_when_one_is_given_up(monkeypatch: pytest.MonkeyPatch, clock: Clock):
    once = answers(monkeypatch, clock, (429, "600"), (429, "600"), b"{}")
    with pytest.raises(SourceError, match="429"):  # 1,200 seconds are more than one question may take
        Web().json(API)
    assert Web().json(f"{API}?next") == {} and gaps(once) == [600.0, 600.0]


def test_a_wait_of_hours_is_not_sat_out_and_not_asked_before(monkeypatch: pytest.MonkeyPatch, clock: Clock):
    once = answers(monkeypatch, clock, (429, "7200"), b"{}")
    with pytest.raises(SourceError, match="429"):
        Web().json(API)
    with pytest.raises(SourceError, match="it is not asked"):
        Web().json(f"{API}?next")
    assert len(once.at) == 1 and clock.now == 1000.0


@pytest.mark.parametrize(("said", "waited"), [((503, "200"), 200.0), (500, 30.0), (400, 30.0)])
def test_another_fault_at_ssb_is_waited_out_and_never_asked_fast(monkeypatch: pytest.MonkeyPatch, clock: Clock, said: Any, waited: float):
    once = answers(monkeypatch, clock, said, b"{}")
    assert Web().json(API) == {} and gaps(once) == [waited]


@pytest.mark.parametrize(("status", "times"), [(400, 2), (403, 1), (404, 1)])
def test_a_request_ssb_does_not_take_is_not_asked_over_and_over(monkeypatch: pytest.MonkeyPatch, clock: Clock, status: int, times: int):
    once = answers(monkeypatch, clock, status)
    with pytest.raises(SourceError, match=str(status)):
        Web().json(API)
    assert len(once.at) == times
