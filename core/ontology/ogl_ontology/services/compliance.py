"""Checks the compliance log of a system that runs a service, and writes the compliance report (issue #191).

A system built from a build basis writes one **record** for each transaction (a decision, a sum, a letter). The record
names every rule of the steps it took, the source behind each rule, the facts with where they came from, every
calculation with what went in and what came out, and whether a system or a person decided. ``check_record`` holds it
against the build basis and works every sum out again with our own code; ``report`` puts many records together.

**The system does not judge itself.** It says what it did, and this code, which it did not write, says whether that is shown.

**A pass is not a proof that the law was followed.** It shows that the transaction follows the rules in the build basis.
Those rules are a draft an AI session wrote, and the report says so for as long as the basis is ``unreviewed``. A log can
also be complete and untrue: whether a letter was sent on the day it says, only a check at the kommune can tell.

``breach`` is something the record shows to be wrong. ``not_shown`` is something it should show and does not.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from collections import Counter
from collections.abc import Iterable, Mapping
from hashlib import sha256
from pathlib import Path
from typing import Any

from .build_basis import LEGAL, document_id
from .engines import calculate

FORMAT = "1"
RESULTS = ("applied", "not_relevant", "waiting", "sent_to_person")
UNUSED = ("not_relevant", "waiting")   # the rule has given no answer in this record, so only the reason is asked for
WHAT = {   # every finding this code can make: how grave it is, and what it means
    "altered": ("breach", "Loggen er endret etter at den ble skrevet"),
    "out_of_order": ("breach", "Loggen henger ikke sammen med posten før"),
    "other_basis": ("not_shown", "Systemet bygger på en annen utgave av grunnlaget"),
    "malformed": ("not_shown", "Posten mangler noe formatet krever"),
    "personal_number": ("breach", "Loggen har noe som ligner et fødselsnummer"),
    "rule_left_out": ("not_shown", "En regel i steget er ikke nevnt"),
    "unknown_rule": ("not_shown", "Regelen finnes ikke i grunnlaget"),
    "no_source": ("not_shown", "Regelen er ikke knyttet til kilden sin"),
    "not_in_force": ("breach", "Bygger på en regel som ikke gjaldt den dagen"),
    "other_law_text": ("not_shown", "Bygger på en annen utgave av lovteksten"),
    "wrong_sum": ("breach", "Svaret blir et annet når vi regner det ut på nytt"),
    "no_sum": ("not_shown", "Regnestykket eller prøven bak svaret mangler"),
    "system_judged": ("breach", "Systemet avgjorde noe et menneske skal avgjøre"),
    "no_role": ("not_shown", "Rollen til den som avgjorde, mangler"),
    "no_reason": ("not_shown", "Begrunnelsen mangler"),
    "no_evidence": ("not_shown", "Det regelen krever at systemet viser, mangler"),
    "fact_unexplained": ("not_shown", "En opplysning mangler kilde eller tidspunkt"),
    "went_ahead": ("breach", "Saken gikk videre selv om regelen sa stopp"),
    "too_late": ("breach", "Fristen er brutt"),
}
STOPS = ("allowed", "may_be_decided", "told_in_time", "may_decide", "may_send", "may_issue", "may_make_plan", "may_start", "may_close", "may_get_start_permit",
         "may_continue", "may_teach", "may_use", "may_share")   # an answer of false here means that the step is not done
_FIELDS = ("record_format", "id", "system", "service_type", "basis_version", "happened_on", "steps", "rules", "calculations", "facts", "previous", "hash")
_HASH = re.compile(r"\b[0-9a-f]{64}\b")   # a fingerprint can hold eleven digits in a row
_ELEVEN = re.compile(r"(?<!\d)\d{6} ?\d{5}(?!\d)")


def _plain(value: Any) -> Any:
    """Whole numbers without decimals, so that every programming language writes the same text."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, Mapping):
        return {k: _plain(v) for k, v in value.items()}
    return [_plain(v) for v in value] if isinstance(value, list) else value


def fingerprint(value: Any) -> str:
    """SHA-256 of the value as JSON: keys in order, no spaces, letters as they are, whole numbers without decimals."""
    return sha256(json.dumps(_plain(value), ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def seal(record: Mapping[str, Any], previous: str | None) -> dict[str, Any]:
    """The record with the fingerprint of the one before it and its own, so that a change afterwards can be seen."""
    whole = {**record, "previous": previous}
    whole.pop("hash", None)
    return {**whole, "hash": fingerprint(whole)}


def _same(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= 0.01 + 1e-9
    if isinstance(a, Mapping) and isinstance(b, Mapping):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(map(_same, a, b))
    return a == b


def _numbers(entry: Mapping[str, Any]) -> list[Any]:
    """The calculations a rule points to: one number, or a list when the rule needs several."""
    n = entry.get("calculation")
    return n if isinstance(n, list) else [] if n is None else [n]


def _in_force(source: Mapping[str, Any], day: str) -> bool:
    return source["state"] != "not_in_force" or bool(source.get("in_force_from")) and source["in_force_from"] <= day


def sources_of(basis: Mapping[str, Any], rule: Mapping[str, Any], day: str) -> list[dict[str, str]]:
    """What a record names behind a rule on a day: each law section, or another source, that applies then."""
    sources = {s["id"]: s for s in basis["sources"]}
    named = [{"source": b["source"], **({"section": b["section"]} if b.get("section") else {})} for b in rule["basis"] if _in_force(sources[b["source"]], day)]
    return [n for i, n in enumerate(named) if n not in named[:i]]


def kinds_of(basis: Mapping[str, Any]) -> dict[str, list[str]]:
    """The kinds of calculation that stand behind each rule, by the tests that try the rule. A rule with none needs no calculation."""
    kinds: dict[str, list[str]] = {}
    for t in basis["tests"]:
        for r in t["rules"]:
            if t["kind"] not in kinds.setdefault(r, []):
                kinds[r].append(t["kind"])
    return kinds


def stops_of(basis: Mapping[str, Any]) -> list[str]:
    """The fields of this service's answers that stop a step when they are false."""
    return [w for w in STOPS if any(w in t["expect"] for t in basis["tests"])]


def for_a_person(answer: Mapping[str, Any]) -> bool:
    """Whether an answer says that a person must judge, in either of the ways the services say it."""
    return answer.get("handled_by") == "person" or any(v == "person_judges" or isinstance(v, list) and "person_judges" in v for v in answer.values())


def check_record(whole: Mapping[str, Any], record: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Every finding in one record. ``whole`` is the file ``data/build_basis/<service>.json`` that anyone can download."""
    basis, found = whole["basis"], []

    def say(code: str, rule: str | None = None, detail: str = "") -> None:
        finding = {"code": code, "grade": WHAT[code][0], "rule": rule, "detail": detail}
        if finding not in found:
            found.append(finding)

    missing = [f for f in _FIELDS if f not in record]
    if missing or record["record_format"] != FORMAT:
        say("malformed", detail=", ".join(missing) or "record_format")
        return found
    if fingerprint({k: v for k, v in record.items() if k != "hash"}) != record["hash"]:
        say("altered")
    if record["basis_version"] != fingerprint(basis):
        say("other_basis", detail=str(record["basis_version"])[:12])
    if _ELEVEN.search(_HASH.sub("", json.dumps(record, ensure_ascii=False))):
        say("personal_number")
    rules, day = {r["id"]: r for r in basis["rules"]}, record["happened_on"]
    known = {(s["document_id"], str(s["number"]).replace(" ", "").lower()): s["text_version"] for s in whole.get("sections", [])}
    documents = {s["id"]: document_id(s["document"]) for s in basis["sources"] if s["kind"] in LEGAL}
    force = {s["id"]: _in_force(s, day) for s in basis["sources"]}
    kinds = kinds_of(basis)
    fields: dict[str, set[str]] = {}
    for t in basis["tests"]:
        fields.setdefault(t["kind"], set()).update(t["given"], t["expect"])

    sums = []
    for n, c in enumerate(record["calculations"]):
        try:
            answer = calculate(basis, c["kind"], c["given"])
        except (KeyError, TypeError, ValueError) as error:
            sums.append((c, None))
            say("no_sum", detail=f"{n + 1}: {type(error).__name__}")
            continue
        sums.append((c, answer))
        if not _same(answer, c["result"]):
            for r in [e["rule"] for e in record["rules"] if n in _numbers(e)] or [None]:
                say("wrong_sum", r, f"systemet: {json.dumps(c['result'], ensure_ascii=False)}, vi: {json.dumps(answer, ensure_ascii=False)}")
    for f in record["facts"]:
        if not (f.get("name") and f.get("from") and f.get("fetched_on")):
            say("fact_unexplained", detail=str(f.get("name")))
    facts = {f.get("name") for f in record["facts"]}

    strange = set(record["steps"]) - {s["step"] for s in basis["process"]}
    if strange or not record["steps"]:
        say("malformed", detail="steps")   # without a step nothing says which rules the record must name
    named = {e.get("rule") for e in record["rules"]}
    for step in basis["process"]:
        if step["step"] in record["steps"]:
            for r in dict.fromkeys(step["rules"]):
                if r not in named:
                    say("rule_left_out", r)
    for e in record["rules"]:
        rule = rules.get(e.get("rule"))
        if rule is None or e.get("result") not in RESULTS:
            say("unknown_rule" if rule is None else "malformed", e.get("rule"))
            continue
        r = rule["id"]
        if e["result"] in UNUSED:
            if not e.get("reason"):
                say("no_reason", r)
            continue
        allowed = [(b["source"], b.get("section")) for b in rule["basis"]]
        cited = [(b.get("source"), b.get("section")) for b in e.get("basis", [])]
        if not cited or any(c not in allowed for c in cited):
            say("no_source", r)
        for b in e.get("basis", []):
            if not force.get(b.get("source"), True):
                say("not_in_force", r, b["source"])
            text = known.get((documents.get(b.get("source")), str(b.get("section", "")).lower()))
            if text and b.get("text") != text:
                say("other_law_text", r, f"{b['source']} § {b['section']}")
        for name in e.get("facts", []):
            if name not in facts:
                say("fact_unexplained", r, name)
        by = e.get("decided_by")
        if e["result"] == "applied" and rule["decided_by"] == "person" and by != "person":
            say("system_judged", r)
        if by not in ("system", "person"):
            say("malformed", r, "decided_by")
        if by == "person":
            if not e.get("role"):
                say("no_role", r)
            if not e.get("reason"):
                say("no_reason", r)
        numbers = _numbers(e)
        behind = [sums[n] for n in numbers if type(n) is int and 0 <= n < len(sums)]
        if r in kinds and rule["decided_by"] == "system" and (not behind or len(behind) < len(numbers) or any(c.get("kind") not in kinds[r] for c, _ in behind)):
            say("no_sum", r)
        if e["result"] == "applied" and by == "system" and any(answer and for_a_person(answer) for _, answer in behind):
            say("system_judged", r)
        if e["result"] == "applied" and not e.get("stopped") and any(c["result"].get(word) is False for c, _ in behind for word in STOPS):
            say("went_ahead", r)
        shown = e.get("evidence") or {}
        for name in rule["control"]["evidence"]:
            # a fact or an answer the calculation itself does not have is openly shown as not known: the key is there and holds null
            unknown = name in shown and shown[name] is None and any(name in fields.get(c.get("kind"), ()) and {**c["given"], **c["result"]}.get(name) is None for c, _ in behind)
            if shown.get(name) in (None, "") and not unknown:   # an empty list is an answer
                say("no_evidence", r, name)
        for _, answer in behind:
            if rule["control"].get("on_time") and answer and "by" in answer and (shown.get("done_on") or day) > answer["by"]:
                say("too_late", r, f"frist {answer['by']}, gjort {shown.get('done_on') or day}")
    return found


def still_waiting(transactions: Iterable[Mapping[str, Any]]) -> list[dict[str, str]]:
    """The rules a case said would come later and that no later record of the case has answered."""
    last: dict[tuple[str, str], str] = {}
    for t in transactions:
        for e in t["rules"]:
            # "not relevant" in a later step does not answer a rule that was still to come
            if (t["id"], e["rule"]) not in last or e["result"] != "not_relevant":
                last[t["id"], e["rule"]] = e["result"]
    return [{"id": case, "rule": rule} for (case, rule), result in last.items() if result == "waiting"]


def report(wholes: Iterable[Mapping[str, Any]], records: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """One compliance report for every system in the log, in the order the systems first appear."""
    by_service = {w["basis"]["service_type"]: w for w in wholes}
    systems: dict[tuple[str, str, str], dict[str, Any]] = {}
    for record in records:
        service, system = record.get("service_type"), record.get("system") or {}
        key = (str(system.get("name")), str(system.get("version")), str(service))
        if service not in by_service:
            raise ValueError(f"no build basis for {service}")
        s = systems.setdefault(key, {"transactions": [], "last": None})
        found = check_record(by_service[service], record)
        if record.get("previous") != s["last"]:
            found.append({"code": "out_of_order", "grade": "breach", "rule": None, "detail": ""})
        s["last"] = record.get("hash")
        grade = "breach" if any(f["grade"] == "breach" for f in found) else "not_shown" if found else "shown"
        s["transactions"].append({"id": record.get("id"), "happened_on": record.get("happened_on"), "grade": grade, "findings": found,
                                  "rules": [{"rule": e.get("rule"), "result": e.get("result"), "decided_by": e.get("decided_by"), "basis": e.get("basis", [])} for e in record.get("rules", [])]})
    out = []
    for (name, version, service), s in systems.items():
        whole = by_service[service]
        basis = whole["basis"]
        rows = []
        for r in basis["rules"]:
            used = [t for t in s["transactions"] if any(e["rule"] == r["id"] and e["result"] not in UNUSED for e in t["rules"])]
            wrong = {g: sum(any(f["rule"] == r["id"] and f["grade"] == g for f in t["findings"]) for t in s["transactions"]) for g in ("breach", "not_shown")}
            rows.append({"rule": r["id"], "title": r["title"], "decided_by": r["decided_by"], "ask": r["control"]["ask"], "used": len(used), **wrong,
                         "requirements": sum(r["id"] in q.get("rules", []) for q in basis["requirements"]), "tests": [t["id"] for t in basis["tests"] if r["id"] in t["rules"]],
                         "sources": [{"source": b["source"], "section": b.get("section")} for b in r["basis"]]})
        out.append({"system": name, "version": version, "service_type": service, "label": whole.get("label", service), "review_status": basis["review_status"], "generated_by": basis["generated_by"],
                    "grades": {g: sum(t["grade"] == g for t in s["transactions"]) for g in ("shown", "not_shown", "breach")}, "rules": rows, "transactions": s["transactions"],
                    "waiting": still_waiting(s["transactions"]),
                    "findings": dict(Counter(f["code"] for t in s["transactions"] for f in t["findings"]).most_common()),
                    "requirements": {"total": len(basis["requirements"]), "with_a_rule": sum("rules" in q for q in basis["requirements"])},
                    "law_text_checked": bool(whole.get("sections"))})
    return {"systems": out}


GRADES = {"shown": "Vist", "not_shown": "Ikke vist", "breach": "Brudd"}
_STYLE = """body{font:16px/1.5 system-ui,sans-serif;margin:0;background:#f4f6f8;color:#1b2733}main{max-width:60rem;margin:auto;padding:1rem}
section{background:#fff;border:1px solid #ccd5de;border-radius:8px;padding:1rem;margin:1rem 0}h1,h2,h3{line-height:1.2}.note{background:#fff6dc;border-left:4px solid #b7791f;padding:.7rem 1rem}
.n{display:flex;flex-wrap:wrap;gap:.6rem;padding:0;list-style:none}.n li{border:1px solid #ccd5de;border-radius:8px;padding:.5rem .9rem}.n strong{display:block;font-size:1.6rem}
.t{border-radius:4px;padding:0 .4rem;font-size:.85rem;border:1px solid}.shown{background:#e3f4e6;color:#14532d}.not_shown{background:#fff6dc;color:#6b4400}.breach{background:#fbe4e4;color:#7f1d1d}
.r{border-top:1px solid #dde4ea;padding:.6rem 0;overflow-wrap:anywhere}.soft{color:#475569;font-size:.92rem}summary{cursor:pointer;padding:.5rem 0;font-weight:600}"""


def as_html(found: Mapping[str, Any], wholes: Iterable[Mapping[str, Any]], heading: str = "Samsvarsrapport", note: str = "") -> str:
    """The report as one page that opens anywhere: no scripts and nothing fetched."""
    e = html.escape
    bases = {w["basis"]["service_type"]: w["basis"] for w in wholes}

    def source(basis: Mapping[str, Any], b: Mapping[str, Any]) -> str:
        s = next((s for s in basis["sources"] if s["id"] == b["source"]), None)
        if s is None:
            return e(str(b["source"]))
        head = e(s["title"] + (f" § {b['section']}" if b.get("section") else ""))
        return f'<a href="{e(s["url"])}">{head}</a>' if s.get("url") else head

    def tag(grade: str, words: str | None = None) -> str:
        return f'<span class="t {grade}">{e(words or GRADES[grade])}</span>'

    def finding(f: Mapping[str, Any]) -> str:
        return f'<div>{tag(f["grade"])} {e((f["rule"] + ": ") if f["rule"] else "")}{e(WHAT[f["code"]][1])}{e(" (" + f["detail"] + ")") if f["detail"] else ""}</div>'

    parts = []
    for s in found["systems"]:
        basis, total = bases[s["service_type"]], len(s["transactions"])
        unused = [r["rule"] for r in s["rules"] if not r["used"]]
        rules = "".join(f'<div class="r"><strong>{r["rule"]} {e(r["title"])}</strong> '
                        + (tag("breach", f'{r["breach"]} brudd') if r["breach"] else tag("not_shown", f'{r["not_shown"]} ikke vist') if r["not_shown"] else tag("shown") if r["used"] else '<span class="t">Ikke brukt</span>')
                        + f'<div>{e(r["ask"])}</div><div class="soft">Brukt i {r["used"]} saker. {"Et menneske avgjør." if r["decided_by"] == "person" else "Kan automatiseres."} Prøvd i {len(r["tests"])} tester. Kilder: '
                        + ", ".join(dict.fromkeys(source(basis, b) for b in r["sources"])) + "</div></div>" for r in s["rules"])
        cases = "".join(f'<details class="r"><summary>{e(str(t["id"]))} {tag(t["grade"])} <span class="soft">{e(str(t["happened_on"]))}</span></summary>{"".join(map(finding, t["findings"]))}'
                        + "".join(f'<div class="soft">{e(str(x["rule"]))}: {"et menneske" if x["decided_by"] == "person" else "systemet"}{", sendt til et menneske" if x["result"] == "sent_to_person" else ""}. '
                                  + ", ".join(source(basis, b) for b in x["basis"]) + "</div>" for x in t["rules"] if x["result"] not in UNUSED) + "</details>"
                        for t in sorted(s["transactions"], key=lambda t: ("breach", "not_shown", "shown").index(t["grade"])))
        parts.append(f'<section><h2>{e(s["label"])}</h2><p class="soft">System: {e(s["system"])}, versjon {e(s["version"])}</p><ul class="n"><li><strong>{s["grades"]["shown"]} av {total}</strong>saker viser samsvar</li>'
                     f'<li><strong>{s["grades"]["breach"]}</strong>med brudd</li><li><strong>{s["grades"]["not_shown"]}</strong>som ikke viser nok</li></ul>'
                     + ("<h3>Dette ble funnet</h3>" + "".join(f'<div>{n} × {e(WHAT[c][1])}</div>' for c, n in s["findings"].items()) if s["findings"] else "<p>Ingen avvik.</p>")
                     + (f'<h3>Dette gjenstår</h3><p>{len(s["waiting"])} regler er ført som «ikke gjort ennå», og ingen senere post viser at de er gjort. Det er ikke en feil før saken er ferdig.</p>'
                        + "".join(f'<div>{e(str(w["id"]))}: {e(str(w["rule"]))}</div>' for w in s["waiting"]) if s["waiting"] else "")
                     + f'<p>Grunnlaget har {s["requirements"]["total"]} krav fra kildene. {s["requirements"]["with_a_rule"]} har en regel, og resten har en skrevet grunn til å være utenfor.'
                     + (f' Disse reglene er ikke brukt i noen sak i loggen, så rapporten sier ingenting om dem: {", ".join(unused)}.' if unused else "") + "</p>"
                     f'<details><summary>Regel for regel ({len(s["rules"])})</summary>{rules}</details><details><summary>Sak for sak ({total})</summary>{cases}</details></section>')
    drafts = "Reglene er skrevet av KI og ikke validert av en fagperson. " if any(s["review_status"] != "reviewed" for s in found["systems"]) else ""
    return (f'<!doctype html><html lang="nb"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{e(heading)}</title><style>{_STYLE}</style></head><body><main><h1>{e(heading)}</h1>'
            f'<p class="note"><strong>Rapporten viser om sakene følger reglene i grunnlaget. Den beviser ikke at loven er fulgt.</strong> {drafts}'
            f'Regnestykkene er regnet ut på nytt med annen kode enn systemets. At et brev er sendt den dagen loggen sier, må sjekkes i kommunen. {e(note)}</p>{"".join(parts)}</main></body></html>\n')


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the compliance log of one or more systems and write the report.")
    parser.add_argument("records", type=Path, help="the log: one JSON record on each line")
    parser.add_argument("--basis", type=Path, action="append", required=True, help="data/build_basis/<service>.json, once for each service in the log")
    parser.add_argument("--html", type=Path, help="write the report as a page here")
    parser.add_argument("--json", type=Path, help="write the report as data here")
    options = parser.parse_args(arguments)
    wholes = [(w.get("data") or w) for w in (json.loads(p.read_text("utf-8")) for p in options.basis)]
    found = report(wholes, (json.loads(line) for line in options.records.read_text("utf-8").splitlines() if line.strip()))
    if options.html:
        options.html.write_text(as_html(found, wholes), "utf-8")
    if options.json:
        options.json.write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n", "utf-8")
    for s in found["systems"]:
        print(f"{s['system']} {s['version']}, {s['service_type']}: {s['grades']['shown']} shown, {s['grades']['not_shown']} not shown, {s['grades']['breach']} with a breach")
    return 1 if any(s["grades"]["breach"] or s["grades"]["not_shown"] for s in found["systems"]) else 0


if __name__ == "__main__":
    sys.exit(main())
