#!/usr/bin/env python3
"""Before a folder is published: does the page's own reader, run over it, say what the build's database says?

    python scripts/check_export.py DATABASE.sqlite DIST

Runs ``site/portal/reader.js`` in Node over the exported folder and compares with the API on the same database
file: a document, its sections, the references to a much-referred section, the documents of an EU act, the list of last changes, the forms
when the build has them, what the outside links answered (issue #424: no dead one may be offered as a link), and
word and title searches with and without a star. The list of outside links and what they answered are held against the parts they name (issues #1109 and #1056). It also asks the reader for every route of the API but those
in ``LOCAL_ONLY``, and stops when the reader has none. Exits 1 with the differences if any is found. The hard
checks in the build look at the tables; this looks at what a reader of the published site would get.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "core" / "publish"))

from ogl_publish import outsidelinks  # noqa: E402
from ogl_publish.api import ROUTES, Api, all_section_ways, link_status_of  # noqa: E402

# The lists that come in one piece in the export and in pages from the API. One to a line, in alphabetical order (issue #620).
PAGED = (
    "/catalogue-services",
    "/changed-sections",
    "/coming-changes",
    "/decision-sheets",
    "/duty-services",
    "/kor-duties",
    "/ministries",
    "/more-duties",
    "/outdated-references",
    "/reporting-duties",
    "/rule-faults",
    "/supervision-powers",
)

# The routes of the API that the static reader does not answer, as docs/contract/CONTRACT.md says. No view of the page asks for them.
LOCAL_ONLY = (
    "/documents",
    "/documents/{id}/eu-act-mentions",
    "/eu-acts",
    "/lookup",
)
NO_ROUTE = "Denne siden kan ikke svare på "  # reader.js, noRoute


def every_static_route(document: str, section: str, act: str) -> list[tuple[str, dict]]:
    """One request for each route of the API that the static site has too. A document, a section and an EU act are ones the
    build has, since the reader looks them up first; any other id may be unknown, which is an answer of its own."""
    requests = []
    for route in ROUTES:
        path = route.path.removeprefix("/v1")
        if path in LOCAL_ONLY:
            continue
        of = section if path.startswith("/sections/") else document if path.startswith("/documents/") else "x"
        requests.append((path.replace("{id}", of).replace("{act}", act).replace("{code}", "0301").replace("{name}", "x"), {}))
    return requests


def routes_without_answer(requests: list, answers: list) -> list[str]:
    """Only a path the reader has no code for counts: a table the build lacks, or an id it does not know, is answered in words."""
    return [f"{route}: the static reader has no answer for this route" for (route, _), answer in zip(requests, answers)
            if not answer["ok"] and answer["error"].startswith(NO_ROUTE)]


def dead_links_offered(dist: Path, db: sqlite3.Connection) -> list[str]:
    """The links that were dead when last asked and that the page would still offer as links (issue #424).

    The page reads ``data/links_noted.json`` and makes each outside link with one function, which offers no dead one. So that
    file must have every dead link the build's check found, and no other as dead, and the page must make no link past the function."""
    listed = {row["url"] for row in json.loads((dist / "data" / "links_noted.json").read_text("utf-8")) if row["verdict"] == "dead"}
    dead = {row[0] for row in db.execute("SELECT url FROM link_status WHERE verdict = 'dead'")}
    wrong = [f"a dead link is not in links_noted.json: {url}" for url in sorted(dead - listed)[:20]]
    wrong += [f"links_noted.json calls a link dead that the check did not: {url}" for url in sorted(listed - dead)[:20]]
    page = dist / "index.html"
    if page.is_file():
        code = "\n".join(p.read_text("utf-8") for p in (page, *sorted(dist.glob("parts/*.js"))))  # with the parts it fetches when they are opened (issue #1072)
        past = re.findall(r'el\("a", \{ href: ([a-z]\w*\.(?:\w*url|web_address|eli|catalogue_page))\b', code)
        wrong += [f"the page links to {name} without looking at the check" for name in sorted(set(past) - {"body.url"})]  # body.url: the reader's own report on GitHub
    return wrong


def parts_not_as_named(dist: Path, index: str = outsidelinks.FILE, folder: str = outsidelinks.PARTS) -> list[str]:
    """Where the parts of a list are not what its index says of them: the outside links (issue #1109), or what they answered (issue #1056).

    Every part is looked at, so one run names all that is wrong. The weekly link check reads the same files from the site and
    stops at the first fault, which would be after the publish."""
    try:
        said = json.loads((dist / index).read_text("utf-8"))
        named = [(part["file"], part["links"], part["bytes"], part["sha256"]) for part in said["parts"]]
        total = said["links"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        return [f"{index} could not be read as a list of parts: {type(error).__name__}: {error}"]
    wrong, urls = [], []
    names = [name for name, *_ in named]
    there = sorted(path.relative_to(dist).as_posix() for path in (dist / folder).rglob("*") if path.is_file())
    wrong += [f"{index} names {name} more than once" for name in sorted({name for name in names if names.count(name) > 1})]
    wrong += [f"{name} is in the folder, and {index} does not name it" for name in there if name not in names]
    for name, links, size, checksum in named:
        if name not in there:
            wrong.append(f"{index} names {name}, which is not in the folder")
            continue
        data = (dist / name).read_bytes()
        if len(data) != size or hashlib.sha256(data).hexdigest() != checksum:
            wrong.append(f"{name} is not the part {index} names: the size or the checksum differs")
        try:
            held = [row["url"] for row in json.loads(data)]
        except (ValueError, KeyError, TypeError) as error:
            wrong.append(f"{name} could not be read as a list of links: {type(error).__name__}")
            continue
        urls += held
        if len(held) != links:
            wrong.append(f"{name} holds {len(held)} links, and {index} says {links}")
        if len(data) > outsidelinks.PART_BYTES and len(held) != 1:   # a single larger row has a part alone
            wrong.append(f"{name} is {len(data)} bytes; the limit for a part is {outsidelinks.PART_BYTES}")
    if len(urls) != total:
        wrong.append(f"the parts hold {len(urls)} links, and {index} says {total}")
    if len(set(urls)) != len(urls):
        wrong.append(f"{len(urls) - len(set(urls))} links stand more than once in the parts of {index}")
    return wrong


def answers_not_kept(dist: Path, db: sqlite3.Connection) -> list[str]:
    """Where what the links answered is not the same in the folder as in the build, row by row (issue #1056)."""
    wrong = parts_not_as_named(dist, outsidelinks.STATUS_FILE, outsidelinks.STATUS_PARTS)
    if wrong:
        return wrong
    parts = json.loads((dist / outsidelinks.STATUS_FILE).read_text("utf-8"))["parts"]
    held = {row["url"]: row for part in parts for row in json.loads((dist / part["file"]).read_text("utf-8"))}
    built = {row["url"]: row for row in link_status_of(db)}
    return [f"what this link answered is not the same in {outsidelinks.STATUS_PARTS} and in the build: {url}"
            for url in sorted(held.keys() | built.keys()) if held.get(url) != built.get(url)][:20]


def main(argv: list[str]) -> int:
    database, dist = Path(argv[0]), Path(argv[1])
    node = shutil.which("node")
    if node is None:
        print("check_export: node is not installed, so the page's reader cannot be run; nothing is published unchecked", file=sys.stderr)
        return 1
    api = Api(database)
    db = api.db
    document = db.execute('SELECT id FROM "document" ORDER BY sections DESC, id LIMIT 1').fetchone()[0]
    section = db.execute('SELECT id FROM "section" ORDER BY referred_by DESC, id LIMIT 1').fetchone()[0]
    act = db.execute('SELECT act FROM "eu_act_document" GROUP BY act ORDER BY COUNT(*) DESC, act LIMIT 1').fetchone()[0]
    words = [r[0] for r in db.execute("SELECT title FROM section WHERE title GLOB '[A-Za-z][a-z][a-z][a-z][a-z]*' ORDER BY id LIMIT 400")]
    word = next((w.split()[0].lower().strip(".,()") for w in words[200:] if w.split()[0].isalpha() and len(w.split()[0]) > 5), "kommunen")
    requests = [
        (f"/documents/{document}", {}), (f"/documents/{document}/sections", {"limit": 200}),
        (f"/sections/{section}", {}), (f"/sections/{section}/referred-by", {"limit": 200}),
        (f"/eu-acts/{act}", {"limit": 200}), ("/changes", {"limit": 200}),
        ("/search", {"q": word, "limit": 200}), ("/search", {"q": word[:4] + "*", "limit": 200}),
        ("/search", {"q": word, "in": "document", "limit": 200}),
        ("/search", {"q": word, "in": "outside_text", "limit": 200}), ("/search", {"q": word[:4] + "*", "in": "outside_text", "limit": 200}),
    ]
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'form_link'").fetchone():
        with_forms = db.execute('SELECT to_id FROM "form_link" WHERE to_kind = \'section\' AND to_id IS NOT NULL GROUP BY to_id ORDER BY COUNT(*) DESC, to_id LIMIT 1').fetchone()[0]
        on_document = db.execute('SELECT to_document_id FROM "form_link" WHERE in_build = 1 GROUP BY to_document_id ORDER BY COUNT(*) DESC, to_document_id LIMIT 1').fetchone()[0]
        a_form = db.execute('SELECT id FROM "form" ORDER BY legal_bases DESC, id LIMIT 1').fetchone()[0]
        requests += [(f"/sections/{with_forms}/forms", {"limit": 200}), (f"/documents/{on_document}/forms", {"limit": 200}),
                     (f"/forms/{a_form}", {}), ("/forms", {"limit": 200}), ("/forms-not-in-packs", {"limit": 200})]
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'document_indicator'").fetchone():
        most = db.execute('SELECT document_id FROM "document_indicator" ORDER BY sections_with_a_count DESC, document_id LIMIT 1').fetchone()[0]
        requests += [("/screening", {"limit": 200}), ("/screening", {"by": "acts_in_notes", "kind": "law", "limit": 200}),
                     ("/screening", {"by": "referring_documents", "limit": 200, "after": "200"}), (f"/documents/{most}/screening", {"by": "referring_documents", "limit": 200})]
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'duty_candidate'").fetchone():
        for kind in ("law", "forskrift"):
            most = db.execute('SELECT c.document_id, MIN(c.section_id) FROM "duty_candidate" AS c JOIN "document" AS d ON d.id = c.document_id WHERE d.kind = ? '
                              'GROUP BY c.document_id ORDER BY COUNT(*) DESC, c.document_id LIMIT 1', (kind,)).fetchone()
            requests += [("/duties", {"kind": kind, "limit": 200}), (f"/documents/{most[0]}/duties", {"limit": 200}), (f"/sections/{most[1]}/duties", {})]
        requests += [("/duties", {"limit": 200}), ("/screening", {"by": "duty_candidates", "limit": 200})]
        requests += [("/duty-candidates", {"kind_of_duty": "plan", "limit": 200}), ("/duty-candidates", {"kind": "forskrift", "chain_level": "input", "limit": 200})]
    whole = []  # routes whose whole answer must be the same from the folder and from the database
    named = db.execute('SELECT ministries FROM "document" WHERE ministries IS NOT NULL ORDER BY json_array_length(ministries) DESC, id LIMIT 1').fetchone()
    whole += [(f"/documents/{on}/later-law", {}) for on, in db.execute("SELECT id FROM \"document\" WHERE kind = 'law' ORDER BY id LIKE 'law:1967-02-10%' DESC, id LIMIT 2")]   # the administration act has one
    whole += [("/country", {}), ("/ministries", {})] + [(f"/ministries/{name}", {}) for name in (json.loads(named[0]) if named else [])]
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'ministry_budget'").fetchone():   # one with a page of its own
        whole += [(f"/ministries/{name}", {}) for name, in db.execute('SELECT ministry FROM "ministry_budget" ORDER BY ministry LIMIT 1')]
    for table, route in (("court_decision_section", "court-decisions"), ("preparatory_remark", "preparatory-works"), ("bill_remark", "bill-remarks"), ("circular_requirement", "circular-requirements")):
        if db.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (table,)).fetchone():
            most = db.execute(f'SELECT section_id FROM "{table}" GROUP BY section_id ORDER BY COUNT(*) DESC, section_id LIMIT 1').fetchone()
            whole += [(f"/sections/{on}/{route}", {}) for on in ([most[0]] if most else []) + [section]]
            if route == "circular-requirements" and most:
                whole.append((f"/documents/{db.execute('SELECT document_id FROM section WHERE id = ?', most).fetchone()[0]}/{route}", {}))
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'past_year_change'").fetchone():
        whole += [("/past-year-changes", {}), ("/twin-time", {})]
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'law_sheet'").fetchone():
        whole.append(("/law-stack", {}))
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'in_force_decree'").fetchone():
        for lov_id, number, on in db.execute('SELECT d.lov_id, s.number, s.id FROM "in_force_decree" AS i JOIN "document" AS d ON d.id = i.document_id '
                                                    'JOIN "section" AS s ON s.document_id = d.id ORDER BY i.state IS NULL, s.id LIMIT 1'):
            requests += [(f"/documents/law:{lov_id}", {}), (f"/sections/{on}", {})]
            whole.append(("/cite", {"q": f"LOV-{lov_id} § {number}"}))
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'act_origin'").fetchone():
        noted = db.execute('SELECT c.section_id, c.document_id FROM "section_change" AS c JOIN "act_origin" AS o ON o.act_id = c.act_id WHERE c.section_id IS NOT NULL '
                           'GROUP BY c.section_id ORDER BY COUNT(*) DESC, c.section_id LIMIT 1').fetchone()
        a_law = db.execute('SELECT act_id FROM "act_origin" WHERE in_build = 1 ORDER BY act_id DESC LIMIT 1').fetchone()[0]
        old = db.execute("SELECT id FROM document WHERE kind = 'law' AND id < 'law:2001' ORDER BY id LIMIT 1").fetchone()[0]
        last = db.execute('SELECT c.document_id FROM "document_change" AS c JOIN "act_origin" AS o ON o.act_id = c.act_id ORDER BY c.document_id LIMIT 1').fetchone()[0]
        whole += [(f"/sections/{noted[0]}/changes", {}), (f"/documents/{a_law}/origin", {}), (f"/documents/{old}/origin", {}), (f"/documents/{last}/changes", {})]
        if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'storting_case_decision'").fetchone():
            most_votes = db.execute('SELECT n.law_decision_id FROM "storting_case_decision" AS n JOIN "storting_case" AS c ON c.id = n.case_id ORDER BY c.votes DESC, n.law_decision_id LIMIT 1').fetchone()[0]
            two_cases = db.execute('SELECT law_decision_id FROM "storting_case_decision" GROUP BY law_decision_id ORDER BY COUNT(*) DESC, law_decision_id LIMIT 1').fetchone()[0]
            no_act = db.execute('SELECT law_decision_id FROM "storting_case_decision" ORDER BY act_id IS NOT NULL, law_decision_id LIMIT 1').fetchone()[0]
            whole += [(f"/law-decisions/{most_votes}", {}), (f"/law-decisions/{two_cases}", {}), (f"/law-decisions/{no_act}", {}), ("/law-decisions", {"limit": 200})]
        if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'service_area_link'").fetchone():
            area, on = db.execute('SELECT service_area_id, section_id FROM "service_area_link" ORDER BY service_area_id DESC LIMIT 1').fetchone()
            line = db.execute('SELECT id FROM "service_area_cost" ORDER BY id DESC LIMIT 1').fetchone()[0]
            of_line = db.execute('SELECT service_area_id FROM "service_area_cost" WHERE id = ?', (line,)).fetchone()[0]
            whole += [("/service-areas", {}), (f"/service-areas/{area}", {}), (f"/sections/{on}/service-areas", {}), (f"/sections/{section}/service-areas", {}),
                      (f"/service-areas/{of_line}/kommuner/0301", {}), (f"/service-areas/{of_line}/kommuner/1820", {}),
                      (f"/service-areas/{of_line}/kommuner", {"line": line, "limit": 200}), (f"/service-areas/{of_line}/kommuner", {"limit": 200, "after": "200"})]
        if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'kommune_population'").fetchone():
            whole += [(f"/kommuner/{row[0]}", {}) for row in db.execute('SELECT DISTINCT region_code FROM "kommune_population" ORDER BY region_code LIMIT 3')]
            whole += [("/kommuner", {})]
        if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'service_production'").fetchone():
            whole += [("/service-production", {}), *((f"/service-production/{row[0]}", {}) for row in db.execute('SELECT DISTINCT region_code FROM "service_production_kommune" ORDER BY region_code LIMIT 3'))]
        if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'kostra_function_part'").fetchone():
            whole += [(f"/kostra-functions/{code}", {}) for code in ("202", "222", "FGK8b")]
        if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'service_type'").fetchone():
            a_type, on = db.execute('SELECT service_type_id, section_id FROM "service_type_basis" WHERE section_id IS NOT NULL ORDER BY section_id LIMIT 1').fetchone()
            body = db.execute('SELECT authority_name FROM "catalogue_service" WHERE authority_name IS NOT NULL GROUP BY authority_name ORDER BY COUNT(*) DESC, authority_name LIMIT 1').fetchone()[0]
            whole += [("/service-types", {}), (f"/service-types/{a_type}", {}), (f"/sections/{on}/service-types", {}), (f"/sections/{section}/service-types", {}),
                      (f"/sections/{on}/services", {}), (f"/sections/{section}/services", {}),
                      ("/catalogue-services", {"limit": 200}), ("/catalogue-services", {"limit": 200, "after": "1600"}), ("/catalogue-services", {"authority": body, "limit": 200})]
            if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'section_service_tie'").fetchone():
                whole += [(f"/sections/{r[0]}/services", {}) for r in db.execute('SELECT MIN(section_id) FROM "section_service_tie" GROUP BY via ORDER BY via')]
        if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'service_build_basis'").fetchone():
            written = db.execute('SELECT service_type_id FROM "service_build_basis" ORDER BY basis IS NULL, service_type_id LIMIT 1').fetchone()[0]
            without = db.execute('SELECT service_type_id FROM "service_build_basis" WHERE basis IS NULL ORDER BY service_type_id LIMIT 1').fetchone()
            whole += [("/build-basis", {})] + [(f"/service-types/{t}/build-basis", {}) for t in dict.fromkeys([written, *(without or ())])]
        if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'coming_change'").fetchone():
            whole += [("/coming-changes", {"limit": 200}), ("/coming-changes", {"limit": 200, "after": "200"}), ("/coming-changes", {"on": "kommune", "limit": 200}), ("/coming-changes", {"on": "fylkeskommune", "limit": 200})]
            whole += [(f"/documents/{r[0]}/coming-changes", {}) for r in db.execute('SELECT document_id FROM "coming_change" GROUP BY document_id ORDER BY COUNT(*) DESC, document_id LIMIT 2')]
        if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'changed_section'").fetchone():
            most = db.execute('SELECT document_id FROM "changed_section" GROUP BY document_id ORDER BY COUNT(*) DESC, document_id LIMIT 1').fetchone()[0]
            whole += [("/changed-sections", {"limit": 200}), ("/changed-sections", {"limit": 200, "after": "200"}), (f"/documents/{most}/changed-sections", {}),
                      (f"/documents/{old}/changed-sections", {})]
            whole += [("/changed-sections", {"kind": kind, "limit": 200}) for kind in ("law", "forskrift")]
            whole += [("/changed-sections", {"on": on, "limit": 200}) for on, table in (("forms", "form_link"), ("service-types", "service_type"), ("duties", "duty_candidate"))
                      if db.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (table,)).fetchone()]
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'section_change_marking'").fetchone():
        # a section with an act that marks it while its note leaves the act out (issue #206), and one whose note names every act that marks it
        for in_note in (0, 1):
            found = db.execute('SELECT section_id FROM "section_change_marking" WHERE in_note = ? ORDER BY section_id LIMIT 1', (in_note,)).fetchone()
            if found:
                whole.append((f"/sections/{found[0]}/changes", {}))
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'supervision_power'").fetchone():
        most = db.execute('SELECT section_id FROM "supervision_power" GROUP BY section_id ORDER BY COUNT(*) DESC, section_id LIMIT 1').fetchone()
        power_section = most[0] if most else section   # a build may have the table and no row; the answers must still be the same
        supervision = [("/supervision-powers", {"limit": 200}), ("/supervision-powers", {"over": "kommune", "limit": 200}),
                       ("/supervision-powers", {"power": "sanction", "limit": 50, "after": "50"}), (f"/sections/{power_section}/supervision-powers", {})]
        whole += supervision
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'outdated_reference'").fetchone():
        whole += [("/outdated-references", {"limit": 200}), ("/outdated-references", {"kind": "forskrift", "limit": 50, "after": "50"})]
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'rule_fault'").fetchone():
        whole += [("/rule-faults", {"limit": 200}), ("/rule-faults", {"responsible": "Kommunal- og distriktsdepartementet", "limit": 20, "after": "20"}), ("/rule-faults", {"state": "open", "limit": 5})]
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'more_duty'").fetchone():
        first = db.execute('SELECT section_id, document_id FROM "more_duty" ORDER BY generated_by IS NULL, id LIMIT 1').fetchone()
        more = [("/more-duties", {"limit": 200}), ("/more-duties", {"kind": "forskrift", "limit": 50, "after": "50"}), (f"/sections/{first[0] if first else section}/more-duties", {})]
        whole += more + ([(f"/documents/{first[1]}/more-duties", {"limit": 5})] if first else [])
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'duty_service'").fetchone():
        first = db.execute('SELECT section_id, document_id FROM "duty_service" ORDER BY id LIMIT 1').fetchone() or (section, "")
        whole += [("/duty-services", {"limit": 200}), ("/duty-services", {"sort": "service", "found": "no", "limit": 50, "after": "50"}), ("/duty-services", {"document": first[1], "limit": 50}),
                  (f"/sections/{first[0]}/duty-service", {})]
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'reporting_duty'").fetchone():
        first = db.execute('SELECT section_id FROM "reporting_duty" ORDER BY id LIMIT 1').fetchone()
        reporting = [("/reporting-duties", {"limit": 200}), ("/reporting-duties", {"asks_for": "report", "recipient": "state", "limit": 200}),
                     ("/reporting-duties", {"kind": "forskrift", "limit": 50, "after": "50"}), (f"/sections/{first[0] if first else section}/reporting-duties", {})]
        whole += reporting
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'kor_link'").fetchone():
        named = db.execute('SELECT to_id, to_document_id FROM "kor_link" WHERE to_kind = \'section\' GROUP BY to_id ORDER BY COUNT(*) DESC, to_id LIMIT 1').fetchone()
        registered = [("/kor-duties", {"limit": 200}), ("/kor-duties", {"limit": 20, "after": "20"})]
        registered += [(f"/sections/{named[0]}/kor-duties", {"limit": 200}), (f"/documents/{named[1]}/kor-duties", {"limit": 5})] if named else []
        whole += registered
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'decision_sheet'").fetchone():
        whole.append(("/decision-sheets", {}))
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'model_text'").fetchone() and db.execute("SELECT 1 FROM \"model_text\" WHERE id LIKE 'change-alternative-%'").fetchone():
        whole.append(("/change-alternatives", {}))
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'model_text'").fetchone() and db.execute("SELECT 1 FROM \"model_text\" WHERE id LIKE 'section-way-%'").fetchone():
        written = next(iter(all_section_ways(db)), None)
        whole += [(f"/sections/{on}/change-alternatives", {}) for on in ([written] if written else []) + [section]]
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'role_brief'").fetchone():
        whole.append(("/role-briefs", {}))
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'model_text'").fetchone() and db.execute("SELECT 1 FROM \"model_text\" WHERE id LIKE 'meeting-step-%'").fetchone():
        whole.append(("/meeting-steps", {}))
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'topic_figure'").fetchone():
        topic, code = db.execute('SELECT topic_id, region_code FROM "topic_figure_kommune" ORDER BY topic_id, region_code LIMIT 1').fetchone()
        whole += [("/topics", {}), (f"/topics/{topic}/kommuner", {}), (f"/kommuner/{code}/topics", {})]
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'service_idea'").fetchone():
        whole.append(("/service-ideas", {}))
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'checklist_reading'").fetchone():
        named = db.execute('SELECT section_id FROM "checklist_reading" WHERE section_id IS NOT NULL ORDER BY section_id LIMIT 1').fetchone()
        whole += [("/building-checklists", {})] + [(f"/sections/{on}/checklist-points", {}) for on in ([named[0]] if named else []) + [section]]
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'service_prototype'").fetchone():
        whole.append(("/service-prototypes", {}))
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'state_service_more'").fetchone():
        resting = db.execute("SELECT json_extract(b.value, '$.section_id') FROM \"state_service_more\" AS s, json_each(s.legal_basis) AS b WHERE json_extract(b.value, '$.section_id') IS NOT NULL LIMIT 1").fetchone()
        whole += [("/state-services", {})] + ([(f"/sections/{resting[0]}/state-services", {})] if resting else [])
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'service_type_kommune'").fetchone():
        shown, code = db.execute("SELECT service_type_id, json_extract(pages, '$[0].kommune_code') FROM \"service_type_kommune\" WHERE pages != '[]' ORDER BY service_type_id LIMIT 1").fetchone()
        whole += [(f"/service-types/{shown}/kommune-pages", {}), (f"/kommuner/{code}/service-pages", {})]
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'form_preview'").fetchone():
        one = db.execute('SELECT id FROM "form_preview" ORDER BY id LIMIT 1').fetchone()
        whole += [("/form-previews", {})] + ([(f"/form-previews/{one[0]}", {})] if one else [])
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'model_text'").fetchone() and db.execute("SELECT 1 FROM \"model_text\" WHERE id LIKE 'background-%'").fetchone():
        whole.append(("/background-texts", {}))
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'model_text'").fetchone() and db.execute("SELECT 1 FROM \"model_text\" WHERE id LIKE 'notice-%'").fetchone():
        whole.append(("/notice-texts", {}))
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'model_text'").fetchone() and db.execute("SELECT 1 FROM \"model_text\" WHERE id LIKE 'hazard-%'").fetchone():
        whole.append(("/hazard-texts", {}))
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'model_text'").fetchone() and db.execute("SELECT 1 FROM \"model_text\" WHERE id LIKE 'assignment-%'").fetchone():
        whole.append(("/ministry-texts", {}))
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'model_text'").fetchone() and db.execute("SELECT 1 FROM \"model_text\" WHERE id LIKE 'firm-%'").fetchone():
        whole.append(("/area-texts", {}))
    with_links = bool(db.execute("SELECT 1 FROM sqlite_master WHERE name = 'link_status'").fetchone())
    if with_links:
        requests += [("/link-status", {"limit": 200}), ("/link-status", {"verdict": "noted", "limit": 200}), ("/link-status", {"verdict": "refused", "limit": 200})]
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'section_kostra_indicator'").fetchone():
        tied = db.execute('SELECT section_id FROM "section_kostra_indicator" ORDER BY section_id LIMIT 1').fetchone()
        indicators = [(f"/sections/{on}/kostra-indicators", {}) for on in ([tied[0]] if tied else []) + [section]]
        whole += indicators
    requests += whole
    probes = every_static_route(document, section, act)
    with tempfile.TemporaryDirectory() as scratch:
        wanted = Path(scratch) / "requests.json"
        wanted.write_text(json.dumps(requests + probes), "utf-8")
        done = subprocess.run([node, str(ROOT / "tests" / "portal_reader_run.js"), str(ROOT / "site" / "portal" / "reader.js"), str(dist), str(wanted)],
                              capture_output=True, text=True)
    if done.returncode != 0:
        print("check_export: the reader could not be run:\n" + done.stderr[-2000:], file=sys.stderr)
        return 1
    lines = [json.loads(line) for line in done.stdout.splitlines()]
    answers, outside = lines[:-1], lines[-1]["fetched_outside_the_folder"]
    wrong: list[str] = dead_links_offered(dist, db) + answers_not_kept(dist, db) if with_links else []
    wrong += parts_not_as_named(dist)
    wrong += routes_without_answer(probes, answers[len(requests):])
    if outside:
        wrong.append(f"the reader asked outside the folder: {outside}")
    for (route, params), answer in zip(requests, answers):
        if not answer["ok"]:
            wrong.append(f"{route} {params}: {answer['error']}")
            continue
        status, theirs = api.answer("GET", "/v1" + route, urlencode(params))
        mine = answer["body"]
        if status != 200:
            wrong.append(f"{route}: the API answered {status}")
        elif mine["build"] != theirs["build"]:
            wrong.append(f"{route}: the folder is build {mine['build']} and the database {theirs['build']}")
        elif (route, params) in whole:
            if any(mine.get(k) != theirs.get(k) for k in ("data", "caveats", "caveats_nb", "caveats_nb_short", "provenance", "statements")):
                wrong.append(f"{route}: the answer differs")
            if route.startswith("/sections/") and route.endswith("/changes") and mine.get("page") != theirs.get("page"):
                wrong.append(f"{route}: the year from which every act marks its changes differs")
            if route in PAGED and mine["page"] != theirs["page"]:
                wrong.append(f"{route} {params}: the page differs")
            if route == "/law-decisions" and any(mine["page"].get(k) != theirs["page"].get(k) for k in ("sessions_read", "law_decisions", "next_after")):
                wrong.append(f"{route}: the sessions read, the number of law decisions or the next page differ")
        elif isinstance(theirs["data"], dict):
            for key in ("id", "title", "number", "text", "sections", "referred_by", "legal_basis", "legal_bases", "document", "in_force_decrees"):
                if key in theirs["data"] and mine["data"].get(key) != theirs["data"][key]:
                    wrong.append(f"{route}: {key} differs")
        elif route == "/search":
            table = params.get("in") or "section"
            match = " ".join(f'"{w.rstrip("*")}"*' if w.endswith("*") else f'"{w}"' for w in params["q"].split())
            shown = ' AND rowid IN (SELECT rowid FROM "outside_text" WHERE withheld IS NULL)' if table == "outside_text" else ""   # what is held back is no hit
            true = db.execute(f"SELECT COUNT(*) FROM {table}_fts WHERE {table}_fts MATCH ?{shown}", (match,)).fetchone()[0]
            if mine.get("total") != true:
                wrong.append(f"search {params}: the folder says {mine.get('total')} and the database {true}")
        else:
            key = "document_id" if "eu-acts" in route else "id"
            if "referred-by" in route:
                if mine["page"]["total_by_type"] != theirs["page"]["total_by_type"]:
                    wrong.append(f"{route}: totals per type differ")
            elif route == "/duties" and any(mine["page"].get(k) != theirs["page"].get(k) for k in ("candidates", "candidates_outside_kommuneloven", "laws", "regulations", "outside_counts", "kinds", "chain_levels")):
                wrong.append(f"{route} {params}: the totals differ")
            elif "forms" in route or route in ("/changes", "/link-status") or "screening" in route or route.endswith("duties") or route == "/duty-candidates":
                # the folder's reader pages by position and the API by key, so the cursors are not compared
                if mine["data"] != theirs["data"] or mine.get("caveats_nb") != theirs.get("caveats_nb") or mine.get("caveats_nb_short") != theirs.get("caveats_nb_short") or mine.get("provenance") != theirs.get("provenance"):
                    wrong.append(f"{route}: the rows, the caveats or the provenance differ")
            elif [r[key] for r in mine["data"]] != [r[key] for r in theirs["data"]]:
                wrong.append(f"{route}: the rows differ")
    print(json.dumps({"checked": [f"{route} {params}" for route, params in requests], "wrong": wrong}, ensure_ascii=False, indent=2))
    return 1 if wrong else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
