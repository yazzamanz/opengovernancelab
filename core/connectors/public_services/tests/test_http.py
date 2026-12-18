"""Network behaviour: retries, back-off, and refusing answers that are not data."""

from __future__ import annotations

import io
import socket
import urllib.error

import pytest

from public_services.http import HttpConfig, NotFound, SourceError, get_json

URL = "https://example.org/api"
FAST = HttpConfig(timeout=1, retries=3, backoff=2.0, max_wait=60)


class Response(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def http_error(code, headers=None):
    return urllib.error.HTTPError(URL, code, "x", headers or {}, None)


def scripted(*steps):
    """An opener that plays the given steps in order: an exception to raise, or bytes to return."""
    calls, waits = [], []
    queue = list(steps)

    def opener(request, timeout):
        calls.append((request.full_url, timeout))
        step = queue.pop(0)
        if isinstance(step, BaseException):
            raise step
        return Response(step)

    return opener, calls, waits


@pytest.mark.parametrize(
    "problem",
    [
        http_error(500),
        http_error(502),
        http_error(503),
        http_error(504),
        http_error(429),
        urllib.error.URLError("connection refused"),
        socket.timeout("timed out"),
        TimeoutError("timed out"),
        ConnectionResetError("reset"),
        b"<html>Service unavailable</html>",
        b"\xff\xfe not text",
    ],
    ids=lambda p: type(p).__name__ if not isinstance(p, urllib.error.HTTPError) else f"http{p.code}",
)
def test_temporary_problems_are_retried_and_then_succeed(problem):
    opener, calls, waits = scripted(problem, problem, b'{"ok": true}')
    assert get_json(URL, config=FAST, opener=opener, sleep=waits.append) == {"ok": True}
    assert len(calls) == 3
    assert waits == [2.0, 4.0]  # exponential back-off


def test_gives_up_with_a_clear_error_after_the_last_attempt():
    opener, calls, waits = scripted(*[http_error(503)] * 4)
    with pytest.raises(SourceError, match=r"gave up on https://example.org/api after 4 attempts; last problem: HTTP 503"):
        get_json(URL, config=FAST, opener=opener, sleep=waits.append)
    assert len(calls) == 4 and waits == [2.0, 4.0, 8.0]


def test_non_json_answer_is_never_returned_as_data():
    opener, _, waits = scripted(*[b"not json"] * 4)
    with pytest.raises(SourceError, match="answer is not JSON"):
        get_json(URL, config=FAST, opener=opener, sleep=waits.append)


def test_retry_after_header_sets_the_wait_and_is_capped():
    opener, _, waits = scripted(http_error(429, {"Retry-After": "7"}), http_error(429, {"Retry-After": "900"}), b"[]")
    assert get_json(URL, config=FAST, opener=opener, sleep=waits.append) == []
    assert waits == [7.0, 60.0]


def test_wait_never_exceeds_max_wait():
    config = HttpConfig(timeout=1, retries=5, backoff=10, max_wait=25)
    opener, _, waits = scripted(*[http_error(500)] * 6)
    with pytest.raises(SourceError):
        get_json(URL, config=config, opener=opener, sleep=waits.append)
    assert waits == [10, 20, 25, 25, 25]


def test_404_is_not_retried_and_has_its_own_error():
    opener, calls, waits = scripted(http_error(404))
    with pytest.raises(NotFound):
        get_json(URL, config=FAST, opener=opener, sleep=waits.append)
    assert len(calls) == 1 and waits == []


@pytest.mark.parametrize("code", [400, 401, 403])
def test_other_client_errors_are_not_retried(code):
    opener, calls, waits = scripted(http_error(code))
    with pytest.raises(SourceError, match=f"HTTP {code}"):
        get_json(URL, config=FAST, opener=opener, sleep=waits.append)
    assert len(calls) == 1 and waits == []


def test_unexpected_success_status_is_refused():
    class Partial(Response):
        status = 206

    def opener(request, timeout):
        return Partial(b"{}")

    with pytest.raises(SourceError, match="unexpected HTTP status 206"):
        get_json(URL, config=HttpConfig(retries=0), opener=opener, sleep=lambda s: None)


def test_timeout_is_configurable_and_passed_to_every_attempt():
    opener, calls, waits = scripted(socket.timeout("slow"), b"{}")
    get_json(URL, config=HttpConfig(timeout=7.5, retries=1, backoff=0), opener=opener, sleep=waits.append)
    assert [timeout for _, timeout in calls] == [7.5, 7.5]
