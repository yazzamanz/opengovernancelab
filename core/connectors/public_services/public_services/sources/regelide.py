"""Regel-IDE's open service catalogue (issue #209): one CPSV-AP-NO file in JSON-LD, read at a pinned commit.

Regel-IDE publishes a small catalogue of public services for families with a
seriously ill child, from its repository (``REPOSITORY``), each with its legal basis as Lovdata ELI addresses at section level. The owner said yes to the
source on 21 December 2026 (issue #209).

What is read, and how:

* **One file only**, ``catalog-full.jsonld``, from the repository's raw files at a commit given in full. The commit is
  the pin; the sha256 of the bytes is written beside it. Nothing else in the repository is read: the actor catalogue
  states no licence and is left out.
* **The file is data, not code.** It is parsed as RDF by ``rdf_file.load_rows`` and goes through the same core as every
  other catalogue (``model.run``). No code is taken from the repository, which has no licence file.
* **The licence is the one the file states.** ``licence_verified`` is true because the catalogue states
  ``dct:license`` NLOD 2.0 in its own data. ``stated_terms`` reads that statement, and a run fails when the catalogue
  or any service in it does not state NLOD 2.0.
* **It is a machine proposal.** The catalogue says of itself that a program made it and that an AI, not a person,
  checked it. ``stated_terms`` keeps those words, so the build can mark every row as unreviewed.
"""

from __future__ import annotations

import hashlib
import json
import re
import urllib.request
from pathlib import Path
from typing import Any, Callable

from .. import __version__
from .. import vocab as v
from ..http import SourceError
from ..model import SourceProfile
from .fdk import parse_lovdata_url

REPOSITORY = "https://github.com/FinnurO/regel-ide"
FILE = "nettside/katalog/tjenester/catalog-full.jsonld"
RAW = "https://raw.githubusercontent.com/FinnurO/regel-ide/{commit}/" + FILE
PAGE = "https://finnuro.github.io/regel-ide/katalog/tjenester/"  # the catalogue as Regel-IDE shows it on GitHub Pages
NLOD = "http://publications.europa.eu/resource/authority/licence/NLOD_2_0"
ATTRIBUTION = "Kilde: Regel-IDE, åpen tjenestekatalog"  # the catalogue's dct:publisher is foaf:name "Regel-IDE"; no person is named (rule 3)
COMMIT_RE = re.compile(r"[0-9a-f]{40}")


def raw_url(commit: str) -> str:
    if not COMMIT_RE.fullmatch(commit):
        raise SourceError(f"{commit!r} is not a full commit id (40 hex digits); a branch name is not a pin")
    return RAW.format(commit=commit)


def profile_for(commit: str) -> SourceProfile:
    return SourceProfile(
        key="regelide",
        jurisdiction="NO",
        source_url=raw_url(commit),
        source_page=PAGE,
        export_mode="passthrough",
        service_types=(v.CPSV_PUBLIC_SERVICE,),
        authority_id_pattern=r"/organizations/(\d{9})$",
        authority_id_scheme="no-orgnr",
        require_authority_id=False,  # "Kommune (hver for sitt område)" is a class of bodies and has no organisation number
        legal_url_parser=parse_lovdata_url,
        legal_url_parser_name="lovdata",
        licence_claimed="NLOD-2.0",
        licence_verified=True,
        licence_evidence=f"dct:license {NLOD} stated for the catalogue and for each service in {FILE}",
        attribution=ATTRIBUTION,
    )


Opener = Callable[[urllib.request.Request, float], Any]


def fetch(commit: str, dest: Path, timeout: float = 60.0, opener: Opener | None = None) -> Path:
    """One request for the one file at the pinned commit. Nothing else is asked for."""
    url = raw_url(commit)
    request = urllib.request.Request(url, headers={"User-Agent": f"opengovernancelab-public-services/{__version__}"})
    try:
        with (opener or (lambda r, t: urllib.request.urlopen(r, timeout=t)))(request, timeout) as response:
            body = response.read()
    except OSError as error:
        raise SourceError(f"cannot read {url}: {error}") from error
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(body)
    return dest


def _value(node: Any) -> Any:
    if isinstance(node, dict):
        return node.get("@value", node.get("@id"))
    return node


def stated_terms(path: Path) -> dict[str, Any]:
    """What the catalogue states about itself: licence, version, date, and its own words on how it was made.

    ``failures`` names what does not hold: the catalogue and every service must state NLOD 2.0.
    """
    try:
        data = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError) as error:
        raise SourceError(f"cannot read {path} as JSON: {error}") from error
    if not isinstance(data, dict):
        raise SourceError(f"{path} is not a JSON-LD catalogue")
    services = [s for s in data.get("dcatno:containsService") or [] if isinstance(s, dict)]
    failures = []
    if _value(data.get("dct:license")) != NLOD:
        failures.append("catalogue_states_nlod")
    without = sorted(str(s.get("dct:identifier") or s.get("@id")) for s in services if _value(s.get("dct:license")) != NLOD)
    if without:
        failures.append("every_service_states_nlod")
    return {
        "catalogue_uri": data.get("@id"),
        "catalogue_licence": _value(data.get("dct:license")),
        "catalogue_version": data.get("owl:versionInfo"),
        "catalogue_modified": _value(data.get("dct:modified")),
        "catalogue_statement": _value(data.get("dct:description")),  # the catalogue's own words, kept as written
        "services_in_file": len(services),
        "services_without_nlod": without,
        "failures": failures,
    }


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
