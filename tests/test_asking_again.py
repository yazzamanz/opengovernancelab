"""Every connector that is asked in each build asks again in the same way, and reads no other site (issues #432 and #519). No network."""

from __future__ import annotations

import io
import urllib.error

import pytest

from public_services import http
from public_services.sources import regelide

REGELIDE_COMMIT = "0" * 40


def _kor():
    from kor.__main__ import SourceError, http_json
    return SourceError, lambda: http_json("https://data.brreg.no/x")


def _oppgaveregisteret():
    from oppgaveregisteret.__main__ import SourceError, http_json
    return SourceError, lambda: http_json("https://data.brreg.no/x")


def _helsedirektoratet():
    from helsedirektoratet.__main__ import Fetcher, SourceError, commentaries
    return SourceError, lambda tmp: Fetcher(tmp / "cache").get(commentaries.SITEMAP, keep=False)


def _regelide():
    return http.SourceError, lambda tmp: regelide.fetch(REGELIDE_COMMIT, tmp / "file").read_text("utf-8")


CONNECTORS = {"kor": _kor, "oppgaveregisteret": _oppgaveregisteret, "helsedirektoratet": _helsedirektoratet, "regelide": _regelide}


@pytest.fixture(params=CONNECTORS)
def connector(request, monkeypatch, tmp_path):
    """The connector's own way of asking, with a stand-in for the network: (its error, ask(*answers) -> the result, the waits)."""
    error, asks = CONNECTORS[request.param]()
    waits: list[float] = []
    monkeypatch.setattr(http.time, "sleep", waits.append)

    def ask(*answers):
        left = list(answers)

        def opener(asked, timeout):
            answer = left.pop(0)
            if isinstance(answer, BaseException):
                raise answer
            return io.BytesIO(answer)

        monkeypatch.setattr(http, "same_site_opener", lambda site=None: opener)
        got = asks(tmp_path) if asks.__code__.co_argcount else asks()
        assert not left
        return got
    return error, ask, waits


def _status(code):
    return urllib.error.HTTPError("https://x.no", code, "x", {}, None)


def test_a_connector_asks_again_when_the_source_is_busy(connector):
    _, ask, waits = connector
    assert ask(_status(503), urllib.error.URLError("no route"), b'{"a": 1}') in ({"a": 1}, '{"a": 1}') and waits == [15.0, 60.0]


def test_a_connector_says_that_the_source_gave_no_answer(connector):
    error, ask, waits = connector
    with pytest.raises(error, match="3 tries"):
        ask(_status(429), _status(429), _status(429))
    assert waits == [15.0, 60.0]


@pytest.mark.parametrize("code", [401, 403])
def test_a_connector_never_asks_again_after_a_refusal(connector, code):
    error, ask, waits = connector
    with pytest.raises(error, match=str(code)):
        ask(_status(code))
    assert waits == []


def test_a_connector_reads_nothing_after_a_redirect_to_another_site(connector):
    error, ask, waits = connector
    with pytest.raises(error, match="redirect to https://elsewhere.org"):
        ask(http.RedirectRefused("https://x.no was not fetched (redirect to https://elsewhere.org)"))
    assert waits == []
