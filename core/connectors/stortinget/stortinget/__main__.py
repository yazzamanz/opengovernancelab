"""Command line entry.

    python -m stortinget session 2026-2027 --out data/derived/stortinget
    python -m stortinget law-cases 2025-2026 --out data/derived/stortinget

``session`` writes ``stortinget_cases_{session}.jsonl``, ``stortinget_decisions_{session}.jsonl``
and ``stortinget_{session}.manifest.json``.

``law-cases`` asks for every law case of the session one by one, with its votes (and for every case of
another type whose reference names a law decision), and for the session's
lists of law decisions and law remarks. Two calls per case, at most 86 a minute. It writes
``stortinget_law_cases_{session}.jsonl``, ``stortinget_publications_{session}.jsonl`` and
``stortinget_law_cases_{session}.manifest.json``.

    python -m stortinget hearings 2025-2026 --out data/derived/stortinget

``hearings`` reads the committee hearings of the session: the cases each was on, the programme of an oral
hearing, and who sent input. One or two calls per hearing. It writes ``stortinget_hearings_{session}.jsonl``,
``stortinget_hearing_cases_{session}.jsonl`` and ``stortinget_hearings_{session}.manifest.json``.

    python -m stortinget recommendations --out data/derived/stortinget [--before FILE]

``recommendations`` reads the committees' recommendations on laws since 2000-2001 and keeps the paragraphs that name a section
(``storting_recommendations.jsonl``). One call per session and one per recommendation that was not read before.

    python -m stortinget audits --out data/derived/stortinget

``audits`` lists Riksrevisjonen's audits since 2023-2024 and keeps its conclusions, graded assessment and advice from the control
committee's recommendation on each (``storting_audits.jsonl``). One call per session and one per audit the committee has dealt with.

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still
written, with ``ok: false``); 2 the source could not be read (nothing is written).
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
import sys
import time
import urllib.parse
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__, api, audits, hearings, lawcases, recommendations, records

STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
LICENCE = {
    "claimed": "NLOD",
    "evidence": f"{api.TERMS_URL} says use follows the Norwegian Licence for Open Government Data (NLOD) "
                "in force at any time. Read on 2026-12-19. The page does not give a version number.",
    "attribution": "Kilde: Stortinget, data.stortinget.no",
    "verified": True,
}


def run(out: Path, session: str, get: api.Get = api.http_get, retrieved_at: str | None = None) -> dict:
    api.check_session(session)
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    sources, built = {}, {}
    for name, list_key, build in (("saker", "saker_liste", records.build_cases),
                                  ("stortingsvedtak", "stortingsvedtak_liste", records.build_decisions)):
        address = api.url(name, sesjonid=session)
        body = get(address)
        provenance = {"source": "stortinget", "source_url": address, "source_sha256": hashlib.sha256(body).hexdigest(),
                      "licence": LICENCE["claimed"], "attribution": LICENCE["attribution"], "retrieved_at": retrieved_at}
        try:
            built[name] = build(api.read(body, list_key), session, provenance)
        except (KeyError, ValueError, TypeError) as error:
            raise api.SourceError(f"{name} could not be read: {type(error).__name__}: {error}") from error
        sources[name] = {"url": address, "sha256": provenance["source_sha256"], "bytes": len(body)}
    cases, decisions = built["saker"], built["stortingsvedtak"]
    case_ids = {c["id"] for c in cases}
    failures = []
    if not cases:
        failures.append("no_cases")
    if len(case_ids) != len(cases) or len({d["id"] for d in decisions}) != len(decisions):
        failures.append("duplicate_ids")
    if any(c["case_type"] is None or c["status"] is None or c["document_group"] is None for c in cases):
        failures.append("unknown_case_code")
    if any(d["kind"] == "other" for d in decisions):
        failures.append("unknown_decision_kind")
    without_case = sum(d["case_id"] not in case_ids for d in decisions)
    budget = [d for d in decisions if d["kind"] == "budget"]
    outputs = {}
    out.mkdir(parents=True, exist_ok=True)
    for label, rows in (("cases", cases), ("decisions", decisions)):
        body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode()
        (out / f"stortinget_{label}_{session}.jsonl").write_bytes(body)
        outputs[f"stortinget_{label}_{session}.jsonl"] = {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}
    manifest = {
        "connector": "stortinget", "connector_version": __version__, "retrieved_at": retrieved_at, "session": session,
        "sources": sources, "cases": len(cases), "decisions": len(decisions),
        "cases_by_type": dict(sorted(Counter(str(c["case_type"]) for c in cases).items())),
        "cases_by_status": dict(sorted(Counter(str(c["status"]) for c in cases).items())),
        "decisions_by_kind": dict(sorted(Counter(d["kind"] for d in decisions).items())),
        # What the connector has no name for, by the value the source gives. Empty when the run is ok on these two checks.
        "unknown_case_codes": dict(sorted(Counter(f"{field}:{c[field + '_code']}" for c in cases for field in ("case_type", "status", "document_group") if c[field] is None).items())),
        "unknown_decision_kinds": dict(sorted(Counter(f"{d['kind_code']} ({d.get('kind_name')})" for d in decisions if d["kind"] == "other").items())),
        "decisions_without_case_in_session": without_case,
        "budget_decisions_with_appropriations": sum(bool(d["appropriations"]) for d in budget),
        "appropriation_rows": sum(len(d["appropriations"]) for d in budget),
        "tables_not_read": sum(d["tables_not_read"] for d in budget),
        "post_rows_without_amount": sum(d["post_rows_without_amount"] for d in budget),
        "source_sha256_note": "The answers carry the time they were made, so the checksums differ on every fetch.",
        "follow_up_of_requests": "not in the source",
        "licence": LICENCE, "outputs": outputs, "failures": failures, "ok": not failures,
    }
    (out / f"stortinget_{session}.manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


LAW_CASE_TYPE = 3  # the number the JSON answer gives a law case (lovsak)
PUBLICATION_LISTS = ("lovvedtak", "lovanmerkning")
PAUSE_SECONDS = 0.7  # the service allows 100 calls a minute; this is at most 86


class Paced:
    """One call at a time, each begun at least ``pause`` seconds after the one before was begun.

    The service counts calls, not the quiet between them, so the time an answer takes is part of the pause. An answer that
    takes longer than the pause is followed by the next call at once: there is never more than one call open."""

    def __init__(self, get: api.Get, pause: float, clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep):
        self.get, self.pause, self.clock, self.sleep = get, pause, clock, sleep
        self.calls = 0
        self.began = 0.0

    def __call__(self, address: str) -> bytes:
        if self.calls and (left := self.began + self.pause - self.clock()) > 0:
            self.sleep(left)
        self.calls += 1
        self.began = self.clock()
        return self.get(address)


def _one(body: bytes, what: str) -> dict:
    try:
        return json.loads(body.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise api.SourceError(f"{what} is not readable JSON: {type(error).__name__}: {error}") from error


def run_law_cases(out: Path, session: str, get: api.Get = api.http_get, retrieved_at: str | None = None,
                  pause: float = PAUSE_SECONDS) -> dict:
    api.check_session(session)
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    fetch = Paced(get, pause)

    def provenance(address: str, body: bytes, **more: str) -> dict:
        return {"source": "stortinget", "source_url": address, "source_sha256": hashlib.sha256(body).hexdigest(),
                "licence": LICENCE["claimed"], "attribution": LICENCE["attribution"], "retrieved_at": retrieved_at, **more}

    listed = api.read(fetch(api.url("saker", sesjonid=session)), "saker_liste")
    # A law decision can be named by a case that is not a law case (a member's bill handled with a proposition).
    # Every case in the list is looked at, and one of another type that names a law decision is read in full too.
    other_type = sorted(row["id"] for row in listed if row.get("type") != LAW_CASE_TYPE
                        and lawcases.in_reference(row.get("henvisning"))["law_decisions"])
    wanted = sorted({row["id"] for row in listed if row.get("type") == LAW_CASE_TYPE} | set(other_type))
    cases = []
    for case_id in wanted:
        address, votes_address = api.url("sak", sakid=str(case_id)), api.url("voteringer", sakid=str(case_id))
        body = fetch(address)
        try:
            case = _one(body, f"case {case_id}")
            votes = api.read(fetch(votes_address), "sak_votering_liste")
            if case.get("id") != case_id:
                raise api.SourceError(f"asked for case {case_id}, got {case.get('id')!r}")
            cases.append(lawcases.build_case(case, votes, session, provenance(address, body, votes_source_url=votes_address)))
        except (KeyError, ValueError, TypeError) as error:
            raise api.SourceError(f"case {case_id} could not be read: {type(error).__name__}: {error}") from error
    publications = []
    for kind in PUBLICATION_LISTS:
        address = api.url("publikasjoner", publikasjontype=kind, sesjonid=session)
        body = fetch(address)
        publications += lawcases.build_publications(api.read(body, "publikasjoner_liste"), kind, session, provenance(address, body))

    listed_decisions = {p["id"] for p in publications if p["publication_type"] == "lovvedtak"}
    referred = {i for c in cases for i in c["law_decision_ids"]}
    failures = []
    if len({c["id"] for c in cases}) != len(cases) or len({p["id"] for p in publications}) != len(publications):
        failures.append("duplicate_ids")
    unknown_types = sorted({str(p["type_code"]) for c in cases for p in c["publications"] if p["type_name"] is None})
    if unknown_types:
        failures.append("unknown_publication_type")
    listed_only = [c["id"] for c in cases if set(c["law_decision_ids_in_reference"]) - set(c["law_decision_ids"])]
    linked_only = [c["id"] for c in cases if set(c["law_decision_ids"]) - set(c["law_decision_ids_in_reference"])]
    outputs = {}
    out.mkdir(parents=True, exist_ok=True)
    for label, rows in (("law_cases", cases), ("publications", publications)):
        body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode()
        (out / f"stortinget_{label}_{session}.jsonl").write_bytes(body)
        outputs[f"stortinget_{label}_{session}.jsonl"] = {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}
    manifest = {
        "connector": "stortinget", "connector_version": __version__, "retrieved_at": retrieved_at, "session": session,
        "calls": fetch.calls, "cases_in_the_sessions_list": len(listed), "cases_read": len(cases),
        "law_cases": sum(c["case_type_code"] == LAW_CASE_TYPE for c in cases),
        "cases_of_another_type_that_name_a_law_decision": [
            {"case": c["id"], "case_type": f"{c['case_type_code']} {c['case_type']}", "reference": c["reference"]}
            for c in cases if c["case_type_code"] != LAW_CASE_TYPE],
        "reference_parts_not_read": [{"case": c["id"], "text": text} for c in cases for text in c["reference_parts_not_read"]],
        "cases_with_a_law_decision": sum(bool(c["law_decision_ids"]) for c in cases),
        "cases_with_a_proposition": sum(bool(c["proposition_ids"]) for c in cases),
        "cases_with_votes": sum(bool(c["votes"]) for c in cases), "votes": sum(len(c["votes"]) for c in cases),
        "publications_by_list": dict(sorted(Counter(p["publication_type"] for p in publications).items())),
        "law_decisions_listed": len(listed_decisions),
        "law_decisions_referred_to_by_a_case_of_this_session": len(referred & listed_decisions),
        "law_decisions_listed_without_a_case_of_this_session": sorted(listed_decisions - referred),
        "law_decisions_referred_to_but_not_in_this_sessions_list": sorted(referred - listed_decisions),
        "publication_references_by_type": dict(sorted(Counter(
            f"{p['type_code']} {p['type_name']}" for c in cases for p in c["publications"]).items())),
        "unknown_publication_type_codes": unknown_types,
        "cases_whose_reference_names_a_law_decision": sum(bool(c["law_decision_ids_in_reference"]) for c in cases),
        "cases_whose_reference_names_a_law_decision_the_publication_list_lacks": listed_only,
        "cases_whose_publication_list_has_a_law_decision_the_reference_lacks": linked_only,
        "cases_whose_reference_names_a_law_remark": sum(bool(c["law_remark_ids_in_reference"]) for c in cases),
        "events_by_code": dict(sorted(Counter(e["code"] for c in cases for e in c["events"]).items())),
        "events_without_a_date": sum(e["date"] is None for c in cases for e in c["events"]),
        "procedures": dict(sorted(Counter(str(c["procedure"]["code"]) for c in cases).items())),
        "event_codes_note": "Stortinget does not document the event codes. They are kept as given; no meaning is added.",
        "not_stored": "who voted what, and the person presiding",
        "source_sha256_note": "The answers carry the time they were made, so the checksums differ on every fetch.",
        "licence": LICENCE, "outputs": outputs, "failures": failures, "ok": not failures,
    }
    (out / f"stortinget_law_cases_{session}.manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def run_hearing_list(out: Path, session: str, get: api.Get = api.http_get, retrieved_at: str | None = None) -> dict:
    """The session's list of hearings and nothing more, in one request: no programme and no input, so no one who took part."""
    api.check_session(session)
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    address = api.url("horinger", sesjonid=session)
    provenance = {"source": "stortinget", "source_url": address, "licence": LICENCE["claimed"], "attribution": LICENCE["attribution"], "retrieved_at": retrieved_at}
    listed = []
    for row in sorted(api.read(get(address), "horinger_liste"), key=lambda r: r["id"]):
        try:
            hearing = hearings.build_hearing(row, [], [], session, provenance, set())
        except (KeyError, ValueError, TypeError) as error:
            raise api.SourceError(f"hearing {row.get('id')} could not be read: {type(error).__name__}: {error}") from error
        # Not asked for, so left out: an empty list would say that nobody took part.
        listed.append({k: v for k, v in hearing.items() if k not in ("programme", "organisations_on_the_programme", "inputs")})
    failures = []
    if len({h["id"] for h in listed}) != len(listed):
        failures.append("duplicate_ids")
    if any(h["status"] is None or h["hearing_type"] is None for h in listed):
        failures.append("unknown_hearing_code")
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in listed).encode()
    name = f"stortinget_hearing_list_{session}.jsonl"
    out.mkdir(parents=True, exist_ok=True)
    (out / name).write_bytes(body)
    manifest = {
        "connector": "stortinget", "connector_version": __version__, "retrieved_at": retrieved_at, "session": session, "calls": 1,
        "hearings": len(listed), "written": sum(h["written"] for h in listed), "by_state_as_written": dict(sorted(Counter(str(h["state_as_written"]) for h in listed).items())),
        "not_asked_for": "the programmes and the inputs", "licence": LICENCE, "outputs": {name: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}},
        "failures": failures, "ok": not failures,
    }
    (out / f"stortinget_hearing_list_{session}.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def run_hearings(out: Path, session: str, get: api.Get = api.http_get, retrieved_at: str | None = None,
                 pause: float = PAUSE_SECONDS) -> dict:
    api.check_session(session)
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    fetch = Paced(get, pause)  # an HTTP error raises SourceError: a failed call is never read as an empty list

    listed_address = api.url("horinger", sesjonid=session)
    listed = api.read(fetch(listed_address), "horinger_liste")
    fetched = []
    for row in sorted(listed, key=lambda r: r["id"]):
        written = bool(row.get("skriftlig"))
        endpoint, list_key = hearings.INPUT_ENDPOINTS[written]  # the one that matches the kind of hearing
        input_address = api.url(endpoint, horingid=str(row["id"]))
        programme, programme_address = [], None
        try:
            if not written:
                programme_address = api.url("horingsprogram", horingid=str(row["id"]))
                programme = api.read(fetch(programme_address), "horingsprogram_liste")
            input_rows = api.read(fetch(input_address), list_key)
            provenance = {"source": "stortinget", "source_url": listed_address, "programme_source_url": programme_address,
                          "inputs_source_url": input_address, "licence": LICENCE["claimed"],
                          "attribution": LICENCE["attribution"], "retrieved_at": retrieved_at}
            fetched.append((row, programme, input_rows, provenance))
        except (KeyError, ValueError, TypeError) as error:
            raise api.SourceError(f"hearing {row.get('id')} could not be read: {type(error).__name__}: {error}") from error
    # The organisations on the session's hearing programmes, as a positive sign that a sender string is one.
    on_programmes = {hearings.normalised(entry["organisation_as_written"]) for _, programme, _, _ in fetched
                     for entry in hearings.programme_entries(programme) if entry["organisation_as_written"]}
    built = []
    for row, programme, input_rows, provenance in fetched:
        try:
            built.append(hearings.build_hearing(row, programme, input_rows, session, provenance, on_programmes))
        except (KeyError, ValueError, TypeError) as error:
            raise api.SourceError(f"hearing {row.get('id')} could not be read: {type(error).__name__}: {error}") from error
    links = hearings.case_links(built)
    failures = []
    if len({h["id"] for h in built}) != len(built):
        failures.append("duplicate_ids")
    if any(h["status"] is None or h["hearing_type"] is None for h in built):
        failures.append("unknown_hearing_code")
    outputs = {}
    out.mkdir(parents=True, exist_ok=True)
    for label, rows in (("hearings", built), ("hearing_cases", links)):
        body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode()
        (out / f"stortinget_{label}_{session}.jsonl").write_bytes(body)
        outputs[f"stortinget_{label}_{session}.jsonl"] = {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}
    oral = [h for h in built if not h["written"]]
    manifest = {
        "connector": "stortinget", "connector_version": __version__, "retrieved_at": retrieved_at, "session": session,
        "calls": fetch.calls, "hearings": len(built), "oral": len(oral), "written": len(built) - len(oral),
        "by_state_as_written": dict(sorted(Counter(str(h["state_as_written"]) for h in built).items())),
        "by_status": dict(sorted(Counter(f"{h['status_code']} {h['status']}" for h in built).items())),
        "by_hearing_type": dict(sorted(Counter(f"{h['hearing_type_code']} {h['hearing_type']}" for h in built).items())),
        "hearings_by_number_of_cases": dict(sorted(Counter(str(len(h["cases"])) for h in built).items())),
        "hearing_case_links": len(links), "cases_with_a_hearing": len({l["case"] for l in links}),
        "oral_hearings_with_a_programme": sum(bool(h["programme"]) for h in oral),
        "programme_lines": sum(len(h["programme"]) for h in built),
        "programme_lines_with_an_organisation": sum(len(h["organisations_on_the_programme"]) for h in built),
        "inputs": sum(len(h["inputs"]) for h in built), "hearings_with_input": sum(bool(h["inputs"]) for h in built),
        "inputs_by_sender_kind": dict(sorted(Counter(i["sender_kind"] for h in built for i in h["inputs"]).items())),
        "senders": "The sender of an input is free text the sender fills in, often a private person's name. It is "
                   "stored only on a positive sign that it is an organisation (it is on a hearing programme of the "
                   "session, or it holds a word only an organisation's name has). Other inputs are kept without "
                   "sender and title; anonymous and private_person are the source's own words. An organisation the "
                   "reader does not recognise is not shown either.",
        "organisation_strings": len({i["organisation_as_written"] for h in built for i in h["inputs"]
                                     if i["organisation_as_written"]}
                                    | {o for h in built for o in h["organisations_on_the_programme"]}),
        "what_this_is": "Participation in the formal channel: who was on a hearing's programme and who sent input.",
        "organisations": "Kept exactly as Stortinget writes them. Two spellings are two strings; nothing is merged.",
        "persons": "A programme line that names people is kept as source text on the hearing. No field, id, index or "
                   "count is made per person.",
        "not_stored": "the text of an input",
        "source_sha256_note": "The answers carry the time they were made, so no checksum of them is recorded.",
        "licence": LICENCE, "outputs": outputs, "failures": failures, "ok": not failures,
    }
    (out / f"stortinget_hearings_{session}.manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


FIRST_RECOMMENDATIONS = 2000  # Norsk Lovtidend's open packs start in 2001, and its first acts were dealt with in 2000-2001
MOST_RECOMMENDATIONS = 900
RECOMMENDATIONS_FILE = "storting_recommendations.jsonl"
FEWEST_RECOMMENDATIONS = 1500  # listed; there were 2,500 acts since 2001 with a recommendation of their own on 22 Dec 2026


def run_recommendations(out: Path, newest: int | None = None, get: api.Get = api.http_get, retrieved_at: str | None = None, pause: float = PAUSE_SECONDS,
                        before: Iterable[Mapping[str, Any]] = (), most: int = MOST_RECOMMENDATIONS) -> dict[str, Any]:
    """The recommendations on laws of every session from 2000-2001 on, the newest first (issue #151). One read before is not asked for again."""
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    fetch = Paced(get, pause)
    newest = newest or datetime.now(timezone.utc).year
    had = {r["publication_id"]: r for r in before}
    rows, laws = [], set()
    for year in range(newest, FIRST_RECOMMENDATIONS - 1, -1):
        session = f"{year}-{year + 1}"
        of_session = api.read(fetch(api.url("publikasjoner", publikasjontype="innstilling", sesjonid=session)), "publikasjoner_liste")
        if any(map(recommendations.without_letter, of_session)):
            laws |= recommendations.on_laws(api.read(fetch(api.url("saker", sesjonid=session)), "saker_liste"))
        rows += of_session
    listed: dict[str, dict[str, Any]] = {}
    for row in rows:
        if found := recommendations.listed(row, laws):
            listed.setdefault(found["publication_id"], found)

    @functools.cache
    def members_of(period: str) -> recommendations.Members:
        rows = api.read(fetch(api.url("representanter", stortingsperiodeid=period, vararepresentanter="true")), "representanter_liste")
        try:
            return recommendations.members(rows)
        except (recommendations.NotRead, KeyError) as error:  # without the list the run stops, and the copy from before stands
            raise api.SourceError(f"the representatives of {period} were not read: {type(error).__name__}: {error}") from error

    records, not_read, left, asked = [], [], 0, 0
    for key, found in listed.items():
        if key in had:
            records.append(recommendations.cleaned(had[key], members_of))
            continue
        if asked >= most:
            left += 1
            continue
        asked += 1
        address = f"{api.BASE}/publikasjon?{urllib.parse.urlencode({'publikasjonid': key})}"  # this one answers in XML only
        try:
            body = fetch(address)
            passages = recommendations.passages(body)
        except (api.SourceError, recommendations.NotRead) as error:
            not_read.append({"publication_id": key, "reason": " ".join(str(error).split())[:200]})
            continue
        page = recommendations.address(key, found["kind"], found["session"])
        records.append(recommendations.cleaned({**found, "id": f"storting:publication:{key}", "document_url": page, "page_url": page, "passages": passages,
                        "provenance": {"page_url": address, "retrieved_at": retrieved_at, "page_sha256": hashlib.sha256(body).hexdigest()}}, members_of))
    failures = []
    if len(listed) < FEWEST_RECOMMENDATIONS:
        failures.append(f"too_few_recommendations_listed: {len(listed)}")
    if len(not_read) > max(20, asked // 10):
        failures.append(f"too_many_not_read: {len(not_read)}")
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    manifest = {
        "connector": "stortinget", "connector_version": __version__, "retrieved_at": retrieved_at, "attribution": LICENCE["attribution"], "licence": LICENCE,
        "calls": fetch.calls, "listed": len(listed), "records": len(records), "asked_for": asked, "left_for_the_next_run": left, "not_read": not_read,
        "passages": sum(len(r["passages"]) for r in records), "passages_that_name_a_person": sum(r["passages_that_name_a_person"] for r in records),
        "passages_that_name_members_only": sum("names_members_only" in p for r in records for p in r["passages"]),
        "outputs": {RECOMMENDATIONS_FILE: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}},
        "failures": failures, "ok": not failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / RECOMMENDATIONS_FILE).write_bytes(body)
    (out / "storting_recommendations.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    return manifest


FIRST_AUDITS = 2023
AUDITS_FILE = "storting_audits.jsonl"
FEWEST_AUDITS = 40  # listed since 2023-2024; there were 58 on 24 Dec 2026


def run_audits(out: Path, newest: int | None = None, get: api.Get = api.http_get, retrieved_at: str | None = None, pause: float = PAUSE_SECONDS,
               fewest: int = FEWEST_AUDITS) -> dict[str, Any]:
    """Riksrevisjonen's audits of every session since 2023-2024, with its own findings where the committee has dealt with them (issue #634)."""
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    fetch = Paced(get, pause)
    now = datetime.now(timezone.utc)
    newest = newest or (now.year if now.month >= 10 else now.year - 1)  # a session opens in October
    listed: dict[str, dict[str, Any]] = {}
    for year in range(newest, FIRST_AUDITS - 1, -1):
        session = f"{year}-{year + 1}"
        for case in api.read(fetch(api.url("saker", sesjonid=session)), "saker_liste"):
            if found := audits.listed(case):  # a case that runs over two sessions is in both lists; the newest list knows most
                listed.setdefault(f"dok3-{found['session']}-{found['number']}", found)
    records, not_read = [], []
    for key, found in sorted(listed.items()):
        record: dict[str, Any] = {**found, "id": f"storting:audit:{key}", "yearly": found["number"] in audits.YEARLY, "document_url": audits.document_address(found["session"], found["number"]),
                                  "case_url": f"https://www.stortinget.no/no/Saker-og-publikasjoner/Saker/Sak/?p={found['case_id']}", "recommendation_url": None,
                                  "conclusions": [], "grades": [], "grades_of": [], "graded_sentences": [], "advice": [], "ministries": [], "ministries_from": None, "read": False,
                                  "provenance": {"page_url": api.url("saker", sesjonid=found["session"]), "retrieved_at": retrieved_at, "page_sha256": None}}
        if found["recommendation"]:
            record["recommendation_url"] = recommendations.address(found["recommendation"], "innst", found["recommendation_session"])
        if found["recommendation"] and not record["yearly"]:
            address = f"{api.BASE}/publikasjon?{urllib.parse.urlencode({'publikasjonid': found['recommendation']})}"
            try:
                body = fetch(address)
                record.update(audits.read(body, found["number"], found["session"]), read=True)
                record["provenance"] = {"page_url": address, "retrieved_at": retrieved_at, "page_sha256": hashlib.sha256(body).hexdigest()}
            except (api.SourceError, recommendations.NotRead) as error:
                not_read.append({"id": record["id"], "reason": " ".join(str(error).split())[:200]})
        records.append(record)
    dealt_with = [r for r in records if r["recommendation"] and not r["yearly"]]
    failures = []
    if len(records) < fewest:
        failures.append(f"too_few_audits_listed: {len(records)}")
    if len(not_read) > max(2, len(dealt_with) // 10):
        failures.append(f"too_many_not_read: {len(not_read)}")
    if any(set(r["ministries"]) - set(audits.MINISTRIES) for r in records):
        failures.append("unknown_ministry")
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    manifest = {
        "connector": "stortinget", "connector_version": __version__, "retrieved_at": retrieved_at, "attribution": LICENCE["attribution"], "licence": LICENCE, "calls": fetch.calls,
        "listed": len(records), "read": sum(r["read"] for r in records), "yearly_collections": sum(r["yearly"] for r in records), "waiting_for_the_committee": sum(not r["recommendation"] for r in records),
        "read_without_conclusions": [r["id"] for r in records if r["read"] and not r["conclusions"]], "read_without_a_ministry": [r["id"] for r in records if r["read"] and not r["ministries"]],
        "not_read": not_read, "outputs": {AUDITS_FILE: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}}, "failures": failures, "ok": not failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / AUDITS_FILE).write_bytes(body)
    (out / "storting_audits.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="stortinget", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("session", help="cases and decisions of one session")
    one.add_argument("session", help="for example 2026-2027")
    one.add_argument("--out", type=Path, required=True)
    one.add_argument("--retrieved-at")
    law = commands.add_parser("law-cases", help="every law case of one session in full, and its law decisions")
    law.add_argument("session", help="for example 2025-2026")
    law.add_argument("--out", type=Path, required=True)
    law.add_argument("--retrieved-at")
    heard = commands.add_parser("hearings", help="the committee hearings of one session and who took part")
    heard.add_argument("session", help="for example 2025-2026")
    heard.add_argument("--out", type=Path, required=True)
    heard.add_argument("--list-only", action="store_true", help="one request: the hearings, their cases and dates, without who took part")
    heard.add_argument("--retrieved-at")
    reasons = commands.add_parser("recommendations", help="the committees' recommendations on laws since 2000-2001: the paragraphs that name a section")
    reasons.add_argument("--out", type=Path, required=True)
    reasons.add_argument("--before", type=Path, help="storting_recommendations.jsonl from an earlier run")
    reasons.add_argument("--most", type=int, default=MOST_RECOMMENDATIONS, help="how many to ask for in this run")
    reasons.add_argument("--retrieved-at")
    audit = commands.add_parser("audits", help="Riksrevisjonen's audits since 2023-2024: its conclusions, grades and advice")
    audit.add_argument("--out", type=Path, required=True)
    audit.add_argument("--retrieved-at")
    args = parser.parse_args(argv)
    try:
        if args.command == "audits":
            manifest = run_audits(args.out, retrieved_at=args.retrieved_at)
            print(json.dumps(manifest, ensure_ascii=False, indent=2))
            return 0 if manifest["ok"] else 1
        if args.command == "recommendations":
            before = [json.loads(line) for line in args.before.read_text("utf-8").splitlines()] if args.before else []
            manifest = run_recommendations(args.out, retrieved_at=args.retrieved_at, before=before, most=args.most)
            print(json.dumps(manifest, ensure_ascii=False, indent=2))
            return 0 if manifest["ok"] else 1
        if args.command == "hearings":
            manifest = (run_hearing_list if args.list_only else run_hearings)(args.out, args.session, retrieved_at=args.retrieved_at)
        elif args.command == "law-cases":
            manifest = run_law_cases(args.out, args.session, retrieved_at=args.retrieved_at)
        else:
            manifest = run(args.out, args.session, retrieved_at=args.retrieved_at)
    except ValueError as error:
        parser.error(str(error))
    except (api.SourceError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in manifest.items() if k != "licence"}, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
