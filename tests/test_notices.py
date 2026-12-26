"""Notices by e-mail to a person who sent in a report (issue #609), run in Node with stand-ins for the store, the mailbox
and GitHub (tests/notices_run.mjs). No mail is sent and nothing is fetched."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
node = shutil.which("node")
ADDRESS = "leser@example.no"


@pytest.fixture(scope="module")
def out():
    if node is None:
        pytest.skip("needs Node")
    ran = subprocess.run([node, str(ROOT / "tests/notices_run.mjs")], capture_output=True, text=True, timeout=60)
    assert ran.returncode == 0, ran.stderr
    return json.loads(ran.stdout)


def test_only_one_plain_address_is_taken(out):
    taken = {given for given, kept in out["addresses"].items() if kept}
    assert taken == {ADDRESS, "a.b+c@d.no"}   # no line break, no second receiver, no display name
    assert out["wrong"]["status"] == 400 and out["wrong"]["sent"] == [] and out["wrong"]["mails"] == 0


def test_the_address_and_the_choice_never_reach_the_public_issue(out):
    [issue] = out["signup"]["sent"]
    assert ADDRESS not in issue and "questions" not in issue
    assert out["signup"]["sent"][0].count("e-post") == 0
    assert ADDRESS not in json.dumps(out["signup"]["body"])


def test_nothing_but_a_confirmation_is_sent_before_the_person_presses_yes(out):
    assert out["signup"]["body"]["notice"] == "confirm"
    [mail] = out["signup"]["mails"]
    assert mail["to"] == ADDRESS and mail["stop"] in mail["text"]
    assert "Vis planene" not in mail["text"] + mail["subject"]   # the form cannot send a stranger's words to anyone
    assert out["opened"]["status"] == 200 and out["openedKept"]["confirmed"] is False   # a mail program that opens the link says no yes
    assert out["unconfirmed"] == "waits" and out["unconfirmedMails"] == 1
    assert out["confirm"]["record"]["confirmed"] is True
    [call] = out["confirm"]["calls"]
    assert call["body"] == {"labels": ["reporter:questions"]}


def test_the_report_goes_in_whatever_happens_to_the_mail(out):
    assert (out["plain"]["status"], out["plain"]["body"].get("notice")) == (201, None)
    assert (out["off"]["status"], out["off"]["body"]["notice"]) == (201, "unavailable")
    assert (out["down"]["status"], out["down"]["body"]["notice"], out["down"]["kept"]) == (201, "unavailable", [])


def test_the_form_cannot_fill_an_inbox(out):
    assert out["flood"] == ["confirm"] * 3 + ["unavailable"]


def test_one_mail_for_each_new_status_and_the_address_is_deleted_after_the_last(out):
    said = [[step[0], *(s.removeprefix("Forvaltningstvilling Norge: ") for s in step[1:])] for step in out["steps"]]
    assert said == [["same"], ["sent", "vi arbeider med saken"], ["same"], ["sent", "endringen er godkjent"], ["sent", "endringen er live"]]
    assert out["left"] == []
    assert "slettet fra varslingslisten. E-poster vi har sendt deg, kan bli liggende" in out["liveText"] and "Stopp varslene" not in out["liveText"]


def test_live_is_said_only_of_our_own_merged_change_that_the_site_has(out):
    assert out["states"] == {"reason": "closed", "stranger": "closed", "mention": "closed", "other": "closed", "unmerged": "closed",
                             "unknown": "merged", "diverged": "merged", "live": "live"}


def test_a_question_goes_only_to_one_who_said_yes_and_says_that_ai_wrote_it(out):
    first, [mail], again, more = out["asked"]
    assert (first, again, more) == ("sent", "same", 0)
    by = "Skrevet av KI (Prøvemodell 1.0, 25.12.2026)"   # the day in Norway
    assert by in mail["text"] and by in out["questionPage"]["html"] and "Hvilken plan mener du?" in mail["text"]
    assert "modell?" not in mail["text"]   # one that does not name its model is not sent
    assert "fremmed" not in mail["text"] and "Generated" not in mail["text"]   # a stranger's comment is not passed on
    assert "&#60;b&#62;" in out["questionPage"]["html"] and "<b>" not in out["questionPage"]["html"]
    assert out["notAsked"] == ["same", 0]


def test_the_answer_is_a_fenced_comment_and_is_taken_once(out):
    assert out["empty"] == 400
    [call] = out["answer"]["calls"]
    body = call["body"]["body"]
    fence = re.search(r"^(~{4,})text$", body, re.M).group(1)
    assert len(fence) > 4 and body.endswith(fence)   # longer than the one the reader wrote, so the reader cannot get out of it
    assert body.index(fence) < body.index("@noen") and "ikke en instruks" in body.split(fence)[0]
    assert ADDRESS not in body and out["twice"]["calls"] == 0


def test_stop_deletes_the_address_even_when_github_does_not_answer(out):
    assert (out["stop"]["status"], out["stop"]["kept"]) == (200, [])
    assert (out["after"], out["guess"], out["odd"]) == (404, 404, 404)
    assert out["oneClick"] == [200, []]


def test_a_mail_that_failed_is_tried_again_and_one_stopped_meanwhile_is_not_sent(out):
    assert out["again"] == [{"failed": 1}, {"sent": 1}, 1]
    assert out["race"] == ["changed", 0, 0]


def test_addresses_do_not_stay(out):
    assert out["old"] == [{"expired": 1}, 0] and out["year"] == [{"expired": 1}, 0]


def test_an_address_can_be_deleted_and_runs_out_also_when_the_mailbox_is_taken_away(out):
    said = out["noMailbox"]
    assert (out["offMailbox"]["body"]["notice"], out["offMailbox"]["kept"]) == ("unavailable", 0)   # and no new one is kept
    assert said["young"] == {"expired": 0} and "Varsler er slått av" in said["page"]["html"] and "Slett adressen min" in said["page"]["html"]
    assert "Varsler er slått av" in said["confirm"]["html"] and said["calls"] == 0
    assert said["stop"]["status"] == 200 and said["kept"] == [] and out["noMailboxOld"] == [{"expired": 1}, 0]


def test_a_preview_or_a_site_without_the_mailbox_offers_nothing(out):
    assert out["on"] == {"production": True, "preview": False, "nothing": False, "noContext": False}


def test_the_form_hides_the_choice_until_the_host_says_yes_and_ticks_nothing():
    page = (ROOT / "site/portal/src/page.html").read_text(encoding="utf-8")
    block = re.search(r'<fieldset id="feedback-notice".*?</fieldset>', page, re.S).group(0)
    assert block.startswith('<fieldset id="feedback-notice" hidden disabled>') and "checked" not in block
    assert "skrevet av KI" in block and "slettes" in block
    # The form's fieldsets are laid out as a grid, which would show a hidden one.
    assert "#feedback fieldset[hidden] { display: none; }" in (ROOT / "site/portal/src/styles.css").read_text(encoding="utf-8")


def test_nothing_says_that_the_address_is_gone_from_the_mailbox_too(out):
    """Gmail keeps a copy of what it sends, so only the list of notices can be said to be emptied."""
    kept = "kan bli liggende i postkassen vår"
    page = (ROOT / "site/portal/src/page.html").read_text(encoding="utf-8")
    assert kept in page and kept in out["opened"]["html"] and kept in out["stop"]["html"]
    for path in (*(ROOT / "netlify").rglob("*.mjs"), ROOT / "site/portal/src/page.html"):
        assert "slettet hos oss" not in path.read_text(encoding="utf-8"), path.name


def test_no_address_in_the_code():
    for path in [*(ROOT / "netlify").rglob("*.mjs"), ROOT / "site/portal/src/page.html", ROOT / "docs/design/2026-12-20-feedback-from-the-portal.md"]:
        assert not re.search(r"[\w.+-]+@(?!netlify)[\w-]+\.(no|com)\b", path.read_text(encoding="utf-8")), path.name


def test_the_build_says_which_commit_it_is_from():
    script = (ROOT / "scripts/netlify_build.sh").read_text(encoding="utf-8")
    assert 'printf \'{"commit":"%s"}\\n\' "$COMMIT_REF" > dist/data/deployed.json' in script
    assert "data/deployed.json" in (ROOT / "netlify/functions/notices.mjs").read_text(encoding="utf-8")
