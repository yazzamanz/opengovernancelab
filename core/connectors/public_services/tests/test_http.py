"""Network behaviour: retries, back-off, and refusing answers that are not data."""

from __future__ import annotations

import email.message
import email.utils
import http.client
import io
import socket
import urllib.error
import urllib.request
import urllib.response
from datetime import datetime, timedelta, timezone

import pytest

from public_services.http import HttpConfig, NoAnswer, NotFound, RedirectRefused, SourceError, get_json, read, same_site_opener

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


# --- read: pages and files, for the connectors that are asked in every build (issues #432 and #519) ---------------------------

def ask(*steps, **more):
    opener, calls, waits = scripted(*steps)
    return lambda: read(URL, "agent", opener=opener, sleep=waits.append, **more), calls, waits


@pytest.mark.parametrize("problem", [http_error(429), http_error(500), http_error(503), http_error(520), urllib.error.URLError("no route"), TimeoutError("slow"),
                                     ConnectionResetError("reset"), http.client.IncompleteRead(b"half")])
def test_a_page_that_does_not_answer_is_asked_for_two_more_times_with_longer_waits(problem):
    asked, calls, waits = ask(problem, problem, b"page")
    assert asked() == (200, b"page") and len(calls) == 3 and waits == [15.0, 60.0]
    asked, calls, waits = ask(problem, problem, problem)
    with pytest.raises(NoAnswer, match="3 tries"):
        asked()
    assert len(calls) == 3 and waits == [15.0, 60.0]


@pytest.mark.parametrize("code", [400, 401, 403, 404, 410, 501, 505])
def test_a_refusal_or_a_page_that_is_gone_is_given_back_and_never_asked_for_again(code):
    asked, calls, waits = ask(http_error(code))
    assert asked() == (code, b"") and len(calls) == 1 and waits == []


def test_the_wait_the_source_asks_for_is_kept_and_a_very_long_one_ends_the_asking():
    asked, calls, waits = ask(http_error(429, {"Retry-After": "40"}), http_error(503, {"Retry-After": "2"}), b"page")
    assert asked() == (200, b"page") and waits == [40.0, 60.0]   # never shorter than our own wait
    at = email.utils.format_datetime(datetime.now(timezone.utc) + timedelta(seconds=100), usegmt=True)
    asked, _, waits = ask(http_error(429, {"Retry-After": at}), b"page")
    assert asked() == (200, b"page") and 90 < waits[0] <= 100
    asked, _, waits = ask(http_error(429, {"Retry-After": "soon"}), b"page")
    assert asked() == (200, b"page") and waits == [15.0]
    asked, calls, waits = ask(http_error(429, {"Retry-After": "3600"}), b"page")
    with pytest.raises(NoAnswer, match="1 try;.*3600 seconds"):
        asked()
    assert len(calls) == 1 and waits == []


class Site(urllib.request.HTTPSHandler):
    """Stands in for the network: each address answers a page, or a redirect to another address."""

    def __init__(self, pages):
        super().__init__()
        self.pages, self.asked = pages, []

    def https_open(self, request):
        self.asked.append(request.full_url)
        to = self.pages[request.full_url]
        headers = email.message.Message()
        if to.startswith("http"):
            headers["Location"] = to
        answer = urllib.response.addinfourl(io.BytesIO(to.encode()), headers, request.full_url, 302 if to.startswith("http") else 200)
        answer.msg = "x"
        return answer


@pytest.mark.parametrize("to, site, followed", [
    ("https://www.body.no/b", None, True),
    ("https://body.no/b", None, False),
    ("https://body.no/b", "body.no", True),
    ("https://cdn.body.no/b", "body.no", True),
    ("https://www.body.no:8443/b", "body.no", False),
    ("http://www.body.no/b", "body.no", False),
    ("https://elsewhere.org/b", "body.no", False),
    ("https://notbody.no/b", "body.no", False),
    ("https://body.no.elsewhere.org/b", "body.no", False),
])
def test_a_redirect_is_followed_only_on_the_same_site_and_over_https(to, site, followed):
    network = Site({"https://www.body.no/a": to, to: "the page"})
    waits = []
    def asked():
        return read("https://www.body.no/a", "agent", opener=same_site_opener(site, network), sleep=waits.append)
    if followed:
        assert asked() == (200, b"the page") and network.asked == ["https://www.body.no/a", to]
    else:
        with pytest.raises(RedirectRefused, match="was not fetched"):
            asked()
        assert network.asked == ["https://www.body.no/a"]   # the other site is never asked
    assert waits == []


def test_get_json_follows_no_redirect_to_another_host_and_does_not_ask_again(monkeypatch):
    network, waits = Site({URL: "https://elsewhere.org/api"}), []
    monkeypatch.setattr("public_services.http.urllib.request.build_opener", lambda *handlers: _opener(*handlers, network))
    with pytest.raises(RedirectRefused, match="elsewhere.org"):
        get_json(URL, sleep=waits.append)
    assert network.asked == [URL] and waits == []


def test_get_json_follows_a_redirect_on_the_same_host(monkeypatch):
    network = Site({URL: URL + "/2", URL + "/2": '{"ok": true}'})
    monkeypatch.setattr("public_services.http.urllib.request.build_opener", lambda *handlers: _opener(*handlers, network))
    assert get_json(URL) == {"ok": True}


_opener = urllib.request.build_opener  # as it was before a test put its own network under it
