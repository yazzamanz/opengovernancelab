#!/usr/bin/env python3
"""Is what the live site serves what we published? Run by hand or on a schedule, from a clone with an up-to-date ``origin/main``.

    git fetch origin main && python scripts/live_match.py [--site https://forvaltningstvilling.no]

It asks the site which commit it was built from, makes the pages again from that commit, and compares them byte for byte: the portal, ``/tvilling/``
in both languages, the code page, the parts they fetch, the reader and the demos. So it sees a script, a link or a word that somebody has
put in after the build. It also sees when the commit is not on main, or did not come in as a merged pull request, and when the domain points elsewhere.

What it does not see: the data files and the pages in ``les/`` (they are made from data that is not in git), the functions behind ``/api/``, and harm that
came in through a pull request that was merged. For the first, check_against_live.py stops a build that has lost much.

Exit code 0: all alike. 1: something differs, and each difference is a line that begins with ALERT. 2: something could not be read, which is not a pass.
It changes nothing anywhere. What to do on an alert: docs/notes/2027-01-02-going-back.md.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parents[1]
REPO = "yazzamanz/opengovernancelab"
SITE = "https://forvaltningstvilling.no"
# The one tag Netlify itself puts in a page, while the owner has its speed measurement on. Only this exact shape is taken out before the comparison.
RUM = re.compile(rb'<script async id="netlify-rum-container" src="/\.netlify/scripts/rum"(?: data-[a-z-]+="[\w.-]*")*></script>')
# Netlify also writes links to the site's own pages shorter: href="les/lover.html" becomes href='/les/lover'. Both sides are put in the short form. A link to another site is left as it is.
LINK = re.compile(r"""href=(["'])(?![a-z][a-z0-9+.-]*:|//|#)([^"'#?\s<>]*)((?:[#?][^"'\s<>]*)?)\1""")
ADDRESSES = {"75.2.60.5"}  # Netlify's, as the owner's DNS is set

# Run with the code of the commit itself, in a folder with nothing but that commit: writes the pages as the export does.
MAKE = """
import sys
from pathlib import Path
root, out = Path(sys.argv[1]), Path(sys.argv[2])
sys.meta_path = [finder for finder in sys.meta_path if "Editable" not in f"{finder!r}{type(finder)!r}"]  # an editable install would give this clone's code instead
sys.path[:0] = [str(root / "core/publish"), str(root / "core/ontology"), str(root / "core/agents/law_graph_agent")]
from ogl_publish import english, plainpages, tvilling
try: from ogl_publish import testgate
except ImportError: testgate = None  # a commit from before the code page
from ogl_publish.portal import served, split
assert Path(plainpages.__file__).is_relative_to(root)
portal, twin = root / "site/portal", root / "site/tvilling"
def put(name, text):
    (out / name).parent.mkdir(parents=True, exist_ok=True)
    (out / name).write_text(text, "utf-8")
front, later = served(portal)
put("index.html", tvilling.lead_front_here(plainpages.front(front)))
page, parts = served(twin)
put("tvilling/index.html", plainpages.front_of_twin(page))
if english.has_words(twin):
    page, more = split(twin / "src", english.change(twin))
    made = english.read(twin)
    put("tvilling/en.html", plainpages.front_of_twin(page, "en", (made["generated_by"], made.get("generated_on"))))
    parts = {**parts, **more}
for name, text in later.items(): put(name, text)
for name, text in parts.items(): put("tvilling/" + name, text)
if (root / "site/velkommen/settings.json").is_file(): testgate.write(out, root / "site" / testgate.FOLDER)
for path in [portal / "reader.js", *sorted((portal / "demo").glob("*/*"))]:
    if path.suffix in (".html", ".js", ".css", ".json"): put(str(path.relative_to(portal)), path.read_text("utf-8"))
"""

Read = Callable[[str], bytes]


def web(address: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": "ogl-live-match"}), timeout=60) as answer:
        return answer.read()


def github(path: str) -> object:
    return json.loads(subprocess.run(["gh", "api", path], check=True, capture_output=True, text=True, timeout=60).stdout)


def made_from(commit: str, folder: Path) -> dict[str, bytes]:
    """The pages as the export writes them from ``commit``."""
    packed = subprocess.run(["git", "archive", commit, "site", "core"], cwd=ROOT, check=True, capture_output=True).stdout
    with tarfile.open(fileobj=BytesIO(packed)) as tar:
        tar.extractall(folder / "source", filter="data")
    out = folder / "out"
    out.mkdir()
    done = subprocess.run([sys.executable, "-c", MAKE, str((folder / "source").resolve()), str(out.resolve())], cwd=folder, capture_output=True, text=True)
    if done.returncode:
        raise ValueError(f"the pages could not be made again from {commit[:9]}: {(done.stderr.strip().splitlines() or ['no word why'])[-1]}")
    return {str(path.relative_to(out)): path.read_bytes() for path in sorted(out.rglob("*")) if path.is_file()}


def short_links(name: str, text: str) -> str:
    def short(link: re.Match[str]) -> str:
        path = urljoin("/" + name, link[2])
        return f"href='{path.removesuffix('.html') if not path.endswith('/index.html') else path.removesuffix('index.html')}{link[3]}'"
    return LINK.sub(short, text)


def differs(name: str, expected: bytes, live: bytes) -> str | None:
    """The first place where the live file is not what was made, or None."""
    if name.endswith(".html"):
        live = RUM.sub(b"", live, count=1)
    if live == expected:
        return None
    ours, theirs = expected.decode("utf-8", "replace"), live.decode("utf-8", "replace")
    if name.endswith(".html"):
        ours, theirs = short_links(name, ours), short_links(name, theirs)
        if ours == theirs:
            return None
    ours, theirs = ours.split("\n"), theirs.split("\n")
    at = next((i for i, (a, b) in enumerate(zip(ours, theirs)) if a != b), min(len(ours), len(theirs)))
    return f"{name} is not what was published: first difference in line {at + 1}"


def compare(pages: dict[str, bytes], site: str, read: Read) -> tuple[list[str], list[str]]:
    """(what differs, what could not be read)."""
    def one(name: str) -> tuple[str | None, str | None]:
        address = f"{site}/{name.removesuffix('index.html')}"
        try:
            return differs(name, pages[name], read(address)), None
        except urllib.error.HTTPError as error:
            return (f"{name} is gone from the site", None) if error.code == 404 else (None, f"{name}: {error}")
        except OSError as error:
            return None, f"{name}: {error}"
    with ThreadPoolExecutor(6) as pool:
        said = list(pool.map(one, pages))
    return [d for d, _ in said if d], [u for _, u in said if u]


def commit_alerts(commit: str, ask: Callable[[str], object]) -> list[str]:
    """Whether the commit is on main and came in as a merged pull request."""
    if ask(f"repos/{REPO}/compare/{commit}...main")["status"] not in ("ahead", "identical"):
        return [f"the site is built from {commit[:9]}, which is not on main"]
    if not any(pull["merged_at"] and pull["base"]["ref"] == "main" for pull in ask(f"repos/{REPO}/commits/{commit}/pulls")):
        return [f"the site is built from {commit[:9]}, which did not come in as a merged pull request"]
    return []


def address_alerts(site: str, read: Read) -> list[str]:
    host = site.split("//")[1]
    found = {one["data"] for one in json.loads(read(f"https://dns.google/resolve?name={host}&type=A")).get("Answer", []) if one["type"] == 1}
    return [] if found and found <= ADDRESSES else [f"{host} points to {', '.join(sorted(found)) or 'nothing'}, not to Netlify"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--site", default=SITE)
    site = parser.parse_args(argv).site.rstrip("/")
    alerts, unread = [], []
    try:
        commit = json.loads(web(f"{site}/data/deployed.json"))["commit"]
        if not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise ValueError("deployed.json names no commit")
        alerts += commit_alerts(commit, github)
        if site == SITE:
            alerts += address_alerts(site, web)
        with tempfile.TemporaryDirectory() as folder:
            pages = made_from(commit, Path(folder))
        different, unread = compare(pages, site, web)
        alerts += different
        if json.loads(web(f"{site}/data/deployed.json"))["commit"] != commit:
            unread.append("a new version was published while this ran: run it again")
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        unread.append(f"{type(error).__name__}: {error}")
    for line in alerts:
        print("ALERT", line)
    for line in unread:
        print("NOT READ", line)
    if not alerts and not unread:
        print(f"ok: {len(pages)} files on {site} are what {commit[:9]} gives")
    return 2 if unread else 1 if alerts else 0


if __name__ == "__main__":
    sys.exit(main())
