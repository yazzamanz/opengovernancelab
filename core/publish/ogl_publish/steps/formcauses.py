"""Why a legal basis a form states is not found in the build (issue #1273).

A form in Oppgaveregisteret states its legal basis by a code (``LOV-1956-12-07-1``), an address or both. When the document
named is not among the current laws and central regulations in Lovdata's packs, the form's owner is told "not in our data".
That can mean several things. This step gives each such basis one cause from a short, fixed list, ``CAUSES``, and the
document of Norsk Lovtidend that shows it where there is one. The causes are tried in that order, and the first that holds is
the one given:

- ``no_rule_named``: the register gives neither a code nor an address;
- ``citation_not_read``: it gives one, and it is not a code or an address of a Lovdata document that we can read;
- ``code_without_number``: the code has a date and no number, and several laws or regulations can have the same date;
- ``code_says_law_and_a_regulation_has_this_number``: the code says law, no law has the number, and a central regulation has it;
- ``an_act_says_it_repeals_it``: ``form_basis_repeal`` has a row: an act says in its own words that it repeals the document.
  A program found the sentence and nobody has checked it; that row says so;
- ``amending_act``: the code names a law that Norsk Lovtidend announced under a title that says it changes other laws
  ("Lov om endringer i …"). Such a law does not stand in the pack of current laws: its changes stand in the laws it changes;
- ``local_regulation``: the code names a regulation announced in Norsk Lovtidend avd. II, where local regulations are;
- ``announced_not_in_the_packs``: Norsk Lovtidend avd. I announced the document, and it is not among the current laws and
  central regulations. The packs do not say why;
- ``unknown``: none of the above. The document is in none of the sources we read.

**Nothing is guessed, and nothing is called repealed.** A cause says what the sources show and no more. Which document the
register meant is never chosen for it, not even where its title names a law of today. Norsk Lovtidend is read from 2001 on:
a document from before then that was never changed or repealed in Lovtidend has the cause ``unknown``. A cause is given only from a
source this build has: without the packs of Norsk Lovtidend, ``amending_act``, ``local_regulation`` and
``announced_not_in_the_packs`` cannot be given, and those bases have ``unknown``. ``notes.form_link_causes.read`` names the
sources that were read.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from ..build import Build
from ..tables import Column, Table

CAUSES = ("no_rule_named", "citation_not_read", "code_without_number", "code_says_law_and_a_regulation_has_this_number",
          "an_act_says_it_repeals_it", "amending_act", "local_regulation", "announced_not_in_the_packs", "unknown")
# Each input the step can read, and the table that comes from it. A source the build does not have is not named.
ANNOUNCEMENTS = "announcements"   # changedsections.ANNOUNCEMENTS: every act of Norsk Lovtidend avd. I, by id
_FROM_TABLES = {"form_basis_repeal": "repeals", "act_origin": "law_origin", "local_regulation": "local_regulations"}

FORM_LINK_CAUSE = Table(
    name="form_link_cause", sources=("form_links",),
    description="Why a legal basis a form states is not found in the build: one cause from a fixed list, for every row of form_link that does not land on a document of this build.",
    key=("link_id",), indexes=(("cause", "link_id"), ("form_id", "link_id")),
    columns=(
        Column("link_id", nullable=False, description="the row of form_link"),
        Column("form_id", nullable=False),
        Column("cause", nullable=False, description="one of " + ", ".join(CAUSES) + "; the first in that order that holds"),
        Column("act_id", description="the document of Norsk Lovtidend, or the regulation in the pack, that shows the cause; null for no_rule_named, citation_not_read, "
                                     "code_without_number and unknown"),
        Column("act_title", description="its title as Lovdata writes it, where the build has it"),
        Column("changes", "json", description="for amending_act, the laws the act's header says it changes, as Lovdata names them; else null. Which of them the form means is not said"),
    ))
TABLES = (FORM_LINK_CAUSE,)

# A law whose title says that it changes other laws: "Lov om endringer i …", "Lov om endringar i …", "Lov om midlertidige endringer i …".
_AMENDING = re.compile(r"^lov\s+om\s+(?:\w+\s+)?endring(?:er|ar)?\s+i\b", re.IGNORECASE)


def _ids(path: str | Path, key: str) -> set[str]:
    return {json.loads(line)[key] for line in Path(path).read_text("utf-8").splitlines() if line.strip()}


def cause_of(link: Mapping[str, Any], *, repealed: Mapping[str, Mapping[str, Any]], laws: Mapping[str, Mapping[str, Any]],
             local: Mapping[str, Mapping[str, Any]], announced: set[str], regulations: Mapping[str, Mapping[str, Any]]) -> tuple[str, str | None, str | None, list[str] | None]:
    """(cause, act id, act title, laws changed) for one row of form_link that lands on nothing."""
    document = link.get("to_document_id")
    if not document:
        return ("citation_not_read" if link.get("date_code_as_written") or link.get("target_url") else "no_rule_named"), None, None, None
    if document.endswith("-0"):
        return "code_without_number", None, None, None
    if same := regulations.get(document):
        return "code_says_law_and_a_regulation_has_this_number", same["id"], same.get("title"), None
    if found := repealed.get(document):
        return "an_act_says_it_repeals_it", found["act_id"], found.get("act_title"), None
    if (law := laws.get(document)) and _AMENDING.match(law.get("title") or ""):
        return "amending_act", document, law.get("title"), law.get("changes")
    if regulation := local.get(document):
        return "local_regulation", document, regulation.get("title"), None
    if document in announced or document in laws:
        return "announced_not_in_the_packs", document, (laws.get(document) or {}).get("title"), None
    return "unknown", None, None, None


def run(build: Build, options: Mapping[str, Any]) -> None:
    tables = set(build.tables)
    names = {i.name for i in build.inputs}
    read = sorted({source for table, source in _FROM_TABLES.items() if table in tables} | ({ANNOUNCEMENTS} if ANNOUNCEMENTS in names else set()))
    repealed = {r["document_id"]: r for r in build.rows("form_basis_repeal")} if "form_basis_repeal" in tables else {}
    laws = {r["act_id"]: {"title": r["title"]} for r in build.rows("act_origin")} if "act_origin" in tables else {}
    if laws and "law_origin" in names:
        # The laws an act changes are in the connector's file, not in act_origin; act_origin counts them.
        for line in Path(build.input("law_origin").path).read_text("utf-8").splitlines():
            if line.strip() and (record := json.loads(line)).get("law") in laws:
                laws[record["law"]]["changes"] = list(record.get("changes_laws") or []) or None
    local = {r["id"]: r for r in build.rows("local_regulation")} if "local_regulation" in tables else {}
    announced = _ids(build.input(ANNOUNCEMENTS).path, "act") if ANNOUNCEMENTS in names else set()
    titles = {r["id"]: r.get("title") for r in build.rows("document")}
    regulations = {r["to_document_id"]: {"id": r["regulation_with_the_same_number"], "title": titles.get(r["regulation_with_the_same_number"])}
                   for r in build.rows("form_link") if r.get("regulation_with_the_same_number")}

    rows = []
    for link in build.rows("form_link"):
        if link["to_id"] or link["in_build"]:
            continue
        cause, act, title, changes = cause_of(link, repealed=repealed, laws=laws, local=local, announced=announced, regulations=regulations)
        rows.append({"link_id": link["id"], "form_id": link["form_id"], "cause": cause, "act_id": act, "act_title": title, "changes": changes})
    sources = ("form_links", *(n for n in ("repeals", "law_origin", "local_regulations", ANNOUNCEMENTS) if n in names))
    build.add(replace(FORM_LINK_CAUSE, sources=sources), rows)

    links = {r["id"]: r for r in build.rows("form_link")}
    build.check_none("form link causes: every cause is one of the fixed list", [r["link_id"] for r in rows if r["cause"] not in CAUSES])
    build.check_none("form link causes: every basis that lands on nothing has a cause", sorted(
        {i for i, r in links.items() if not r["to_id"] and not r["in_build"]} - {r["link_id"] for r in rows}))
    build.check_none("form link causes: no basis that lands has a cause", [r["link_id"] for r in rows if links[r["link_id"]]["to_id"]])
    build.check_none("form link causes: an act that says it repeals is one form_basis_repeal names",
                     [r["link_id"] for r in rows if r["cause"] == "an_act_says_it_repeals_it" and links[r["link_id"]]["to_document_id"] not in repealed])
    by = Counter(r["cause"] for r in rows)
    forms = {cause: len({r["form_id"] for r in rows if r["cause"] == cause}) for cause in CAUSES}
    build.notes["form_link_causes"] = {
        "is": "why a stated basis lands on nothing, from the sources named in read; the first cause in the list that holds. Nothing is guessed, and a cause is never that the document is repealed",
        "read": read, "links": len(rows), "forms": len({r["form_id"] for r in rows}),
        "links_by_cause": {c: by[c] for c in CAUSES}, "forms_by_cause": forms,
    }
