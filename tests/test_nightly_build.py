"""scripts/nightly_build.py: the nightly run is green only when a build it began was published, and never prints the hook."""

import datetime as dt
import importlib.util
import io
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location("nightly_build", Path(__file__).resolve().parents[1] / "scripts" / "nightly_build.py")
nightly = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(nightly)
HOOK = "https://api.netlify.com/build_hooks/secret-part"
NOW = dt.datetime(2026, 12, 25, 3, 11, tzinfo=dt.timezone.utc)


def deploy(state: str, at: str = "2026-12-25T03:11:05.000Z", context: str = "production") -> dict:
    return {"id": "d1", "state": state, "created_at": at, "context": context, "published_at": at if state == "ready" else None, "admin_url": "https://app.netlify.com/x"}


def run(monkeypatch, answers, hook=HOOK, call=lambda *a, **k: io.BytesIO()):
    monkeypatch.setenv("NETLIFY_BUILD_HOOK", hook)
    left = list(answers)
    return nightly.main(read=lambda: left.pop(0) if len(left) > 1 else left[0], call=call, pause=lambda s: None, now=lambda: NOW)


def test_it_waits_until_the_build_is_published(monkeypatch):
    assert run(monkeypatch, [[], [deploy("building")], [deploy("ready")]]) == 0


@pytest.mark.parametrize("answer", [[deploy("error")], [deploy("building")], [], [deploy("ready", "2026-12-24T10:01:00.000Z")], [deploy("ready", context="deploy-preview")]])
def test_a_failed_a_stuck_and_a_missing_build_are_not_a_good_night(monkeypatch, answer):
    assert run(monkeypatch, [answer]) == 1


def test_no_hook_starts_nothing_and_says_so(monkeypatch, capsys):
    assert run(monkeypatch, [[deploy("ready")]], hook="", call=None) == 1
    assert "not set" in capsys.readouterr().out


def test_the_address_of_the_hook_is_not_printed_when_the_call_fails(monkeypatch, capsys):
    def refuse(request, timeout):
        raise OSError(request.full_url)

    assert run(monkeypatch, [[]], call=refuse) == 1
    assert "secret-part" not in capsys.readouterr().out
