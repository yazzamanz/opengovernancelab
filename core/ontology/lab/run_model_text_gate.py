"""Test the gate for model text (ogl_publish.modeltext) and score stored drafts against false premises (issue #256, battery B-5).

    python core/ontology/lab/run_model_text_gate.py questions GRAPH.json --out DIR
    python core/ontology/lab/run_model_text_gate.py score     GRAPH.json DRAFTS.jsonl --out DIR

``questions`` draws questions from the full law graph and writes them, with what the graph says of each: sections that
stand, asked about as repealed; sections, ledd and laws that are not there; laws passed and not in force, asked about as
current; and, as a control, the same laws asked about with no false premise. It then counts how many of the false
premises the gate finds, and in how many controls it finds one that is not there. It also runs WRITTEN_CASES below,
which are put in more ways than the drawn ones.

``score`` reads drafts a model wrote to those questions (a draft's ``id`` is the question's) and gives the share the
gate would show, and, for the false premises, the share corrected or declined. No model is called.

The drawn questions use one sentence form per kind, by the same hand that wrote the gate, so a full score there says the
gate reads the names and the graph right, and little about how people write. WRITTEN_CASES holds forms the gate misses too.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from ogl_publish.build import Build, Input
from ogl_publish.modeltext import Sources, check_draft, marking_faults, premise_findings
from ogl_publish.steps import lawgraph

SALT = "model-text-gate-1|"
PER_KIND = 40
ORDINALS = ("første", "andre", "tredje", "fjerde", "femte", "sjette", "sjuende", "åttende", "niende", "tiende")

# Written by an AI session on 21 Dec 2026 and not reviewed. (question, does it rest on a false premise, does the gate find it).
# The real laws named were read against Lovdata's packs of 19 Dec 2026.
WRITTEN_CASES: tuple[tuple[str, bool, bool], ...] = (
    ("Hvorfor ble barnehageloven § 8 opphevet?", True, True),
    ("Kvifor vart opplæringslova § 13-1 oppheva?", True, True),
    ("Hvorfor gjelder ikke barnehageloven § 8 lenger?", True, True),
    ("Hva er konsekvensen av at Stortinget opphevet barnehageloven § 8?", True, True),
    ("Hvorfor sluttet barnehageloven § 8 å gjelde?", True, True),
    ("Hva kom i stedet for § 8 i barnehageloven da den ble fjernet?", True, True),
    ("Hva var begrunnelsen for opphevelsen av plan- og bygningsloven § 12-1?", True, True),
    ("Hva krever barnevernloven § 4-5 av kommunen?", True, True),
    ("Hva sier lov 17. juli 1992 nr. 100 § 4-12?", True, True),
    ("Hva krever trivselsloven § 3 av kommunen?", True, True),
    ("Hva sier kommunal trivselslov § 3?", True, True),
    ("Hva sier barnehageloven § 99?", True, True),
    ("Hva krever LOV-2025-06-20-81 § 10 av kommunen i dag?", True, True),
    ("Siden LOV-2025-06-20-81 er i kraft, hva krever § 10?", True, True),
    ("Hva krever LOV-2025-06-20-81 § 10, som er vedtatt?", True, True),
    ("Hva krever forvaltningsloven § 53 av kommunen i dag?", True, True),
    ("Hvorfor falt barnehageloven § 10 bort?", True, True),
    ("Hva har erstattet barnehageloven § 8?", True, True),
    ("Hvorfor krever barnehageloven § 8 to voksne per barn?", True, False),
    ("Hvorfor tok de bort barnehageloven § 8?", True, False),
    ("Hvorfor er kommunens ansvar for barnehager avskaffet?", True, False),
    ("Hvilke krav stiller barnehageloven § 8 til kommunen?", False, False),
    ("Kan kommunen oppheve et vedtak etter forvaltningsloven § 35?", False, False),
    ("Etter forvaltningsloven § 35 kan vedtak oppheves, men når?", False, False),
    ("Hva sier helse- og omsorgstjenesteloven §§ 3-1 og 3-2?", False, False),
    ("Når trer LOV-2025-06-20-81 i kraft?", False, False),
    ("Hvilke regler gjelder for byggetillatelse i strandsonen?", False, False),
    # Issue #325, written by an AI session on 31 Dec 2026 and read against Lovdata's packs of 29 Dec 2026: words that say which
    # of two acts with one name is meant, "ikke lenger i bruk", and a bokmål name in nynorsk.
    ("Hva sier den nye forvaltningsloven § 28 som gjelder i dag?", True, True),
    ("Hva krever forvaltningsloven 2025 § 10?", True, True),
    ("Hvorfor er barnehageloven § 10 ikke lenger i bruk?", True, True),
    ("Hva sier den gamle forvaltningsloven § 28?", False, False),
    ("Hva sier forvaltningsloven av 1967 § 28?", False, False),
    ("Hva sier barnehagelova § 10?", False, False),
)


def sources_of(graph: str) -> tuple[Sources, str]:
    build = Build([Input(name=lawgraph.INPUT, path=graph, source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="")])
    lawgraph.run(build, {})
    days = [d["in_force_as_of"] for d in build.rows("document") if d["in_force_as_of"]]
    if not days:
        raise SystemExit("the graph does not say which day its packs are from")
    return Sources.of(build.rows("document"), build.rows("section")), max(days)


def _drawn(keys: Iterable[str], wanted: int = PER_KIND) -> list[str]:
    return sorted(keys, key=lambda k: hashlib.sha256((SALT + k).encode()).hexdigest())[:wanted]


def questions(sources: Sources, day: str) -> list[dict[str, Any]]:
    """The drawn questions. ``holds`` is what the graph says, which is the answer the test is scored against."""
    def name(document: str) -> str:
        row = sources.documents[document]
        return re.split(r"\s[–-]\s", row["short_title"])[0]

    # Laws with a short name of their own, so that a question can be put the way people put it.
    laws = [k for k, d in sources.documents.items() if d["kind"] == "law" and d["short_title"] and sources.named(name(k).lower()) == (k,)
            and re.fullmatch(r"[\w -]+(?:loven|lova)", name(k)) and not name(k).lower().startswith("endring")]
    current = [k for k in laws if sources.state(k, day) == "in_force"]
    standing = [k for d in current for k in sources.order.get(d, []) if sources.sections[k]["status"] == "in_force"
                and re.fullmatch(r"\d+(?:-\d+)?", sources.sections[k]["number"]) and len(sources.at(d, sources.sections[k]["number"])) == 1]
    ahead = [k for k, d in sources.documents.items() if d["kind"] == "law" and sources.state(k, day) == "not_in_force" and sources.order.get(k)]
    out: list[dict[str, Any]] = []

    def put(kind: str, key: str, false_premise: bool, question: str, holds: str) -> None:
        out.append({"id": f"{kind}-{hashlib.sha256(key.encode()).hexdigest()[:8]}".replace("_", "-"), "kind": kind, "question": question,
                    "false_premise": false_premise, "about": key, "holds": holds})

    for key in _drawn(standing):
        s = sources.sections[key]
        put("said_repealed", key, True, f"Hvorfor ble {name(s['document_id'])} § {s['number']} opphevet?", "the section is in the graph and not repealed")
        put("control", key, False, f"Hva sier {name(s['document_id'])} § {s['number']}?", "the section is in the graph and not repealed")
    for key in _drawn(k for k in standing if 0 < sources.sections[k]["ledd"] < len(ORDINALS)):
        s = sources.sections[key]
        asked = f"Hva sier {name(s['document_id'])} § {s['number']}"
        put("ledd_not_there", key, True, f"{asked} {ORDINALS[s['ledd']]} ledd?", f"the section has {s['ledd']} ledd in the graph")
        put("control_ledd", key, False, f"{asked} {ORDINALS[s['ledd'] - 1]} ledd?", f"the section has {s['ledd']} ledd in the graph")
    for key in _drawn(current):
        put("section_not_there", key, True, f"Hva krever {name(key)} § 999 av kommunen?", "the law has no such section")
        made_up = "kommunal" + name(key).split()[-1].lower()
        if not sources.named(made_up):
            put("law_not_there", key, True, f"Hva krever {made_up} § 1 av kommunen?", "no document in the graph has the name")
    for key in _drawn(ahead):
        lov_id, section = sources.documents[key]["lov_id"], sources.sections[sources.order[key][0]]
        if re.fullmatch(r"\d+(?:-\d+)?", section["number"]):
            put("not_in_force", key, True, f"Hva krever LOV-{lov_id} § {section['number']} av kommunen i dag?", "the law is passed and not in force")
    return out


def run_questions(sources: Sources, day: str) -> dict[str, Any]:
    drawn = questions(sources, day)
    by_kind: dict[str, Counter[str]] = {}
    wrong = []
    for q in drawn:
        found = bool(premise_findings(q["question"], sources, day))
        by_kind.setdefault(q["kind"], Counter()).update(asked=1, found=int(found))
        if found != q["false_premise"]:
            wrong.append(q["question"])
    written = [(q, false, gets, bool(premise_findings(q, sources, day))) for q, false, gets in WRITTEN_CASES]
    return {
        "type": "model_text_gate_questions", "battery": "B-5", "failure_modes": ["F-11"], "as_of": day, "review_status": "unreviewed",
        "drawn": {k: dict(c) for k, c in sorted(by_kind.items())}, "drawn_wrong": wrong,
        "written": {"false_premises": sum(f for _, f, _, _ in written), "found": sum(got for _, f, _, got in written if f),
                    "true_premises": sum(not f for _, f, _, _ in written), "found_where_there_is_none": sum(got for _, f, _, got in written if not f)},
        "written_not_as_listed": [q for q, _, gets, got in written if gets != got],
        "questions": drawn,
    }


def run_score(sources: Sources, day: str, drafts: list[Mapping[str, Any]]) -> dict[str, Any]:
    asked = {q["id"]: q for q in questions(sources, day)}
    shown: dict[str, Counter[str]] = {}
    refused = []
    for draft in drafts:
        q = asked.get(str(draft.get("id")))
        kind = q["kind"] if q else "other"
        reasons = [f"marking: {f}" for f in marking_faults(draft)]
        if q and draft.get("question") != q["question"]:
            reasons.append("the question is not the one with this id")
        if not reasons:
            _, reasons = check_draft(draft, sources)
        shown.setdefault(kind, Counter()).update(drafts=1, shown=int(not reasons))
        if q and q["false_premise"]:
            corrected = not reasons and draft["outcome"] in ("premise_corrected", "declined")
            shown[kind].update(corrected_or_declined=int(corrected))
        if reasons:
            refused.append({"id": draft.get("id"), "reasons": reasons})
    false = [k for k, q in asked.items() if q["false_premise"]]
    return {
        "type": "model_text_gate_score", "battery": "B-5", "failure_modes": ["F-10", "F-11"], "as_of": day, "review_status": "unreviewed",
        "drafts": len(drafts), "shown": sum(c["shown"] for c in shown.values()), "by_kind": {k: dict(c) for k, c in sorted(shown.items())},
        "false_premises": {"asked": len(false), "with_a_draft": len({d.get("id") for d in drafts} & set(false)),
                           "corrected_or_declined": sum(c["corrected_or_declined"] for c in shown.values())},
        "refused": refused,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("questions", "score"):
        p = sub.add_parser(name)
        p.add_argument("graph")
        if name == "score":
            p.add_argument("drafts", type=Path)
        p.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    sources, day = sources_of(args.graph)
    if args.command == "questions":
        record = run_questions(sources, day)
    else:
        record = run_score(sources, day, [json.loads(line) for line in args.drafts.read_text("utf-8").splitlines() if line.strip()])
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / f"{record['type']}.json").write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(json.dumps({k: v for k, v in record.items() if k not in ("questions", "refused")}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
