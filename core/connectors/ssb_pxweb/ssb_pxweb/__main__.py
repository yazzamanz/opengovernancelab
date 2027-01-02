"""Command line entry.

    python -m ssb_pxweb population --out data/derived/ssb
    python -m ssb_pxweb service-users --out data/derived/ssb
    python -m ssb_pxweb accounts --out data/derived/ssb
    python -m ssb_pxweb function-totals --out data/derived/ssb
    python -m ssb_pxweb duty-indicators --out data/derived/ssb
    python -m ssb_pxweb state-services --out data/derived/ssb
    python -m ssb_pxweb regions --out data/derived/regions
    python -m ssb_pxweb tables --out data/derived/ssb [--variables 14746,11642]

``population`` writes ``ssb_population_by_age.jsonl`` and ``ssb_population.manifest.json``.
``service-users`` writes ``ssb_service_users.jsonl`` and ``ssb_service_users.manifest.json``.
``accounts`` writes ``ssb_kommune_accounts.jsonl`` and ``ssb_kommune_accounts.manifest.json``: the accounts, and one record per
kommune with what its services cost to run and how much of them it delivers (``production``).
``function-totals`` writes ``ssb_kostra_function_totals.jsonl`` and ``ssb_kostra_function_totals.manifest.json``: the whole
country's net and gross expenditure on every KOSTRA function, latest year (issue #191).
``duty-indicators`` writes ``ssb_duty_indicators.jsonl`` and ``ssb_duty_indicators.manifest.json``: the KOSTRA cells that
speak to a duty of the kommuner, latest year (issue #233).
``state-services`` writes ``ssb_state_services.jsonl`` and ``ssb_state_services.manifest.json``: whom the state's own services reach,
the state's staff per ministry, the residents of every age, registered and projected (issue #634), one figure for the whole country on what
it has, how people fare and what it lives by (``country_figures``), what SIM Norge starts from, and how people say they are doing
(``quality_of_life``, issue #1276).
``regions`` writes ``regions.jsonl``, ``region_changes.jsonl`` and ``ssb_regions.manifest.json``.
``tables`` writes ``tables.jsonl``, ``variables.jsonl`` and ``ssb_tables.manifest.json``.

With ``--last-good DIR`` the first six keep the files of each good run in DIR. When SSB then cannot be read, the files kept there are
used, if they are at most 14 days old and for the same set of kommuner, and the run says so in a line that starts with ``[figures]``
(issue #547). They keep the time they were read, and the portal shows that day. A 401 or 403 is a refusal and no fault that passes:
then nothing kept is used.

These six ask SSB at most 30 questions a minute, as SSB's guide says, and join the questions about one table (``together``, issue #951). With
``--shared DIR`` the commands of one build use each other's answers and count the questions together. Start each build with an empty DIR.

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still
written, with ``ok: false``); 2 a source could not be read (nothing is written).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from public_services import last_good
from public_services.http import Refused, SourceError

from . import __version__, accounts, breakdown, catalogue, country_figures, counts, indicators, klass, life_events, map_game, population, production, pxweb, quality_of_life, reference, regions, service_use, simulation, state_services, together, topics, users

STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
RECORDS_FILE = "ssb_population_by_age.jsonl"
MANIFEST_FILE = "ssb_population.manifest.json"
STATE_FILE = "ssb_state_services.jsonl"
STATE_MANIFEST = "ssb_state_services.manifest.json"
MINISTRIES = 16
USERS_FILE = "ssb_service_users.jsonl"
USERS_MANIFEST = "ssb_service_users.manifest.json"
ACCOUNTS_FILE = "ssb_kommune_accounts.jsonl"
ACCOUNTS_MANIFEST = "ssb_kommune_accounts.manifest.json"
INDICATORS_FILE = "ssb_duty_indicators.jsonl"
INDICATORS_MANIFEST = "ssb_duty_indicators.manifest.json"
TOTALS_FILE = "ssb_kostra_function_totals.jsonl"
TOTALS_MANIFEST = "ssb_kostra_function_totals.manifest.json"
# KOSTRA has had about a hundred kommune functions; far fewer means the table was not read whole.
FEWEST_FUNCTIONS = 60


def _day(text: str) -> str:
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a date like 2026-01-01") from None


def _stamp(text: str) -> str:
    try:
        datetime.strptime(text, STAMP_FORMAT)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a UTC timestamp like 2026-12-19T12:00:00Z") from None
    return text


def run_population(out: Path, on: str, alternatives: list[str], retrieved_at: str | None = None, get=pxweb.ask) -> dict:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    kommuner = klass.kommuner_at(on, get)
    records, facts = population.build(kommuner, on[:4], alternatives, get, retrieved_at)
    print(f"[figures] registered population of 1 January {facts['reference_year']} (SSB table {population.REGISTERED_TABLE}), "
          f"kommuner as on {on}", file=sys.stderr)

    failures = []
    if not kommuner:
        failures.append("no_kommuner")
    if facts["kommuner_not_in_registered_table"]:
        failures.append("kommune_missing_in_registered_table")
    if facts["kommuner_not_in_projected_table"]:
        failures.append("kommune_missing_in_projected_table")
    if facts["cells_without_value"]:
        failures.append("cells_without_value")
    ids = [r["id"] for r in records]
    if len(set(ids)) != len(ids):
        failures.append("duplicate_ids")

    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    manifest = {
        "connector": "ssb_pxweb",
        "connector_version": __version__,
        "klass_date": on,
        "retrieved_at": retrieved_at,
        "records": len(records),
        **facts,
        "licence": population.LICENCE,
        "outputs": {RECORDS_FILE: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}},
        "failures": failures,
        "ok": not failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / RECORDS_FILE).write_bytes(body)
    (out / MANIFEST_FILE).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def run_service_users(out: Path, on: str, retrieved_at: str | None = None, get=pxweb.ask) -> dict:
    return _run_tables(out, on, users.TABLES, USERS_FILE, USERS_MANIFEST, retrieved_at, get)


def run_accounts(out: Path, on: str, retrieved_at: str | None = None, get=pxweb.ask) -> dict:
    def every_function(kommuner, get, retrieved_at, earlier):
        dataset = get(pxweb.data_url(accounts.TOTALS_TABLE, accounts.SPENDING_SELECT))
        pxweb.check(dataset, accounts.TOTALS_TABLE)
        return accounts.function_spending(dataset, kommuner, retrieved_at)

    def every_topic(kommuner, get, retrieved_at, earlier):
        records, not_read = topics.read(kommuner, get, retrieved_at, earlier)
        for table in not_read:
            print(f"[figures] SSB table {table} could not be read; the topics are without its figures", file=sys.stderr)
        return records
    return _run_tables(out, on, accounts.TABLES, ACCOUNTS_FILE, ACCOUNTS_MANIFEST, retrieved_at, get, every_function, every_topic, with_production=True, with_earlier_numbers=True)


def run_duty_indicators(out: Path, on: str, retrieved_at: str | None = None, get=pxweb.ask) -> dict:
    return _run_tables(out, on, indicators.TABLES, INDICATORS_FILE, INDICATORS_MANIFEST, retrieved_at, get)


EARLIER_YEARS = accounts.KEY_FIGURE_YEARS + 1  # how far back a change of number can matter: the tables' five years end the year before


def _run_tables(out: Path, on: str, tables, records_file: str, manifest_file: str, retrieved_at, get, *more, with_production: bool = False, with_earlier_numbers: bool = False) -> dict:
    """Fetch the cells named in ``tables`` for the kommuner valid on ``on`` and write records and manifest. Each of ``more`` gives one further record per kommune."""
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    kommuner = klass.kommuner_at(on, get)
    earlier = klass.earlier_numbers(on, f"{int(on[:4]) - EARLIER_YEARS}-01-01", get) if with_earlier_numbers else None
    records, facts = users.build(kommuner, tables, get=get, retrieved_at=retrieved_at, earlier=earlier)
    failures = []
    if with_production:   # one more record per kommune: what its services cost to run, and how much of them it delivers
        produced, facts["production_tables"] = production.build(kommuner, get, retrieved_at)
        records += produced
        if any(t["kommuner_not_in_table"] for t in facts["production_tables"].values()):
            failures.append("kommune_missing_in_table")
    if not kommuner:
        failures.append("no_kommuner")
    if any(t["kommuner_not_in_table"] for t in facts["tables"].values()):
        failures.append("kommune_missing_in_table")
    for further in more:
        found = further(kommuner, get, retrieved_at, earlier)
        if len(found) != len(kommuner):
            failures.append("kommune_missing_in_functions")
        records += found
    ids = [r["id"] for r in records]
    if len(set(ids)) != len(ids):
        failures.append("duplicate_ids")
    failures = sorted(set(failures))
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    manifest = {
        "connector": "ssb_pxweb",
        "connector_version": __version__,
        "klass_date": on,
        "retrieved_at": retrieved_at,
        "records": len(records),
        **facts,
        "licence": population.LICENCE,
        "outputs": {records_file: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}},
        "failures": failures,
        "ok": not failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / records_file).write_bytes(body)
    (out / manifest_file).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def run_function_totals(out: Path, retrieved_at: str | None = None, get=pxweb.ask) -> dict:
    """The whole country's spending on every KOSTRA function, latest year, as SSB sums it: the kommuner's functions (table 12367,
    region EAK) and the fylkeskommuner's (table 12368, region EAFK), and how many people SSB counts in the services they pay for
    (``counts``), and what the spending on each function is made of
    (``breakdown``), and how many each life event happens to in a year (``life_events``). All go in one file; each record names its table, a count has ``type: service_count``
    or ``type: life_event_count`` and a breakdown ``type: function_breakdown``."""
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    records, failures, updated = [], [], {}
    for table, country, select in ((accounts.TOTALS_TABLE, accounts.COUNTRY, accounts.TOTALS_SELECT),
                                   (accounts.FYLKE_TOTALS_TABLE, accounts.FYLKE_COUNTRY, accounts.FYLKE_TOTALS_SELECT)):
        url = pxweb.data_url(table, select)
        dataset = get(url)
        pxweb.check(dataset, table)
        updated[table] = dataset.get("updated")
        found = accounts.function_totals(dataset, url, retrieved_at, table, country)
        if len(found) < FEWEST_FUNCTIONS:
            failures.append("too_few_functions")
        if len({r["year"] for r in found}) != 1:
            failures.append("more_than_one_year")
        records += found
    counted = counts.read(retrieved_at, get)
    records += counted
    records += life_events.read(retrieved_at, get)
    parts = breakdown.read(retrieved_at, get)
    if len([p for p in parts if p["read"] == "use"]) < FEWEST_FUNCTIONS:
        failures.append("too_few_functions_broken_down")
    records += parts
    if len({r["id"] for r in records}) != len(records):
        failures.append("duplicate_ids")
    failures = sorted(set(failures))
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    manifest = {
        "connector": "ssb_pxweb", "connector_version": __version__, "retrieved_at": retrieved_at, "table": accounts.TOTALS_TABLE,
        "table_updated": updated[accounts.TOTALS_TABLE], "region": accounts.COUNTRY,
        "fylkeskommuner": {"table": accounts.FYLKE_TOTALS_TABLE, "table_updated": updated[accounts.FYLKE_TOTALS_TABLE], "region": accounts.FYLKE_COUNTRY}, "records": len(records),
        "service_counts": {r["id"]: {"table": r["table"], "year": r["year"], "table_updated": r["provenance"]["table_updated"]} for r in counted},
        "year": records[0]["year"] if records else None, "licence": population.LICENCE,
        "outputs": {TOTALS_FILE: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}},
        "failures": failures, "ok": not failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / TOTALS_FILE).write_bytes(body)
    (out / TOTALS_MANIFEST).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


REGIONS_FILE, REGION_CHANGES_FILE, REGIONS_MANIFEST = "regions.jsonl", "region_changes.jsonl", "ssb_regions.manifest.json"


def run_state_services(out: Path, retrieved_at: str | None = None, get=pxweb.ask) -> dict:
    """What a ministry's page needs from SSB, for the whole country (issue #634): see ``state_services``."""
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    lines, staff, ages = state_services.series(retrieved_at, get), state_services.staff(retrieved_at, get), state_services.ages(retrieved_at, get)
    country = country_figures.read(retrieved_at, get)
    # What SIM Norge starts from travels in the same file. A table SSB has changed there leaves the simulator without its figures, and never the ministries without theirs.
    start, people, simulation_failed = [], [], None
    try:
        start, people = simulation.figures(retrieved_at, get), simulation.ages(retrieved_at, get)
    except SourceError as error:
        start, people, simulation_failed = [], [], str(error)
        print(f"[figures] SIM Norge has no figures from SSB in this run: {error}", file=sys.stderr)
    # And who uses the services, by age. A table SSB has changed here takes nothing else with it.
    used, use_failed = [], None
    try:
        used = service_use.read(retrieved_at, get)
    except SourceError as error:
        use_failed = str(error)
        print(f"[figures] no users of the services by age in this run: {error}", file=sys.stderr)
    # And electricity and farmed fish year by year, for the reference series (issue #1120), on the same terms.
    power, power_failed = [], None
    try:
        power = reference.read(retrieved_at, get)
    except SourceError as error:
        power_failed = str(error)
        print(f"[figures] no series of electricity and farmed fish in this run: {error}", file=sys.stderr)
    # And how people say they are doing, by group and year (issue #1276), on the same terms.
    quality, quality_failed = [], None
    try:
        quality = quality_of_life.read(retrieved_at, get)
    except SourceError as error:
        quality_failed = str(error)
        print(f"[figures] no quality of life in this run: {error}", file=sys.stderr)
    # And what the game on the map starts from beside the rest (issue #1181), on the same terms.
    on_map, map_failed = [], None
    try:
        on_map = map_game.read(retrieved_at, get)
    except SourceError as error:
        map_failed = str(error)
        print(f"[figures] SIM Norge on the map has no figures of its own from SSB in this run: {error}", file=sys.stderr)
    records = [*lines, *staff, *ages, *country, *start, *people, *used, *power, *quality, *on_map]
    failures = []
    if len({r["id"] for r in records}) != len(records):
        failures.append("duplicate_ids")
    if empty := sorted(r["id"] for r in (*lines, *country) if all(v is None for v in r["years"].values())):
        failures.append("line_without_a_figure")
    if sum("departementet" in r["unit_name"] for r in staff) != MINISTRIES:
        failures.append("not_every_ministry_in_the_staff_table")
    if len({r["age"] for r in ages if r["status"] == "registered"}) != 106:
        failures.append("ages_missing")
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    manifest = {
        "connector": "ssb_pxweb", "connector_version": __version__, "retrieved_at": retrieved_at, "records": len(records), "lines": len(state_services.SERIES), "lines_without_a_figure": empty,
        "newest_year_by_line": {r["line"]: max((y for y, v in r["years"].items() if v is not None), default=None) for r in lines}, "staff_units": len(staff), "ages": len(ages), "simulation_figures": len(start), "simulation_ages": len(people), "simulation_failed": simulation_failed,
        "service_use": len(used), "service_use_failed": use_failed, "reference_lines": len(power), "reference_failed": power_failed,
        "quality_of_life": len(quality), "quality_of_life_failed": quality_failed,
        "map_records": len(on_map), "map_failed": map_failed,
        "licence": population.LICENCE, "outputs": {STATE_FILE: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}}, "failures": failures, "ok": not failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / STATE_FILE).write_bytes(body)
    (out / STATE_MANIFEST).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def run_regions(out: Path, to: str, retrieved_at: str | None = None, get=pxweb.ask) -> dict:
    """Region codes with validity dates, and Klass's list of changes, for kommune, fylke, fylkeskommune and bydel."""
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    periods, changes, facts = regions.build(to, get)
    failures = []
    if not periods:
        failures.append("no_regions")
    if len({r["id"] for r in periods}) != len(periods):
        failures.append("duplicate_ids")
    if any(c["differs_from_codes_at"] for c in facts["classifications"].values()):
        failures.append("periods_differ_from_codes_at")
    # For bydeler Klass has no row of change when the kommune got a new number (Bergen 1201 to 4601 in 2020), so
    # this is a hard check for kommuner, fylker and fylkeskommuner and a stated fact for bydeler.
    if any(c["codes_gone_without_a_change_row"] for c in facts["classifications"].values() if c["level"] != "bydel"):
        failures.append("code_gone_without_a_change_row")
    # The changes of kommuner and fylker must cover the whole history. A list from a later day is accepted only
    # for the classifications where Klass itself has a hole (fylkeskommune).
    if any(c["changes_cover_from"] != regions.FIRST_DAY for c in facts["classifications"].values() if c["level"] in ("kommune", "fylke")):
        failures.append("changes_of_kommune_or_fylke_not_from_the_first_day")
    provenance = {"source": "ssb_klass", "licence": population.LICENCE["claimed"], "licence_verified": population.LICENCE["verified"],
                  "attribution": population.LICENCE["attribution"], "retrieved_at": retrieved_at}
    outputs = {}
    out.mkdir(parents=True, exist_ok=True)
    for name, records in ((REGIONS_FILE, periods), (REGION_CHANGES_FILE, changes)):
        body = "".join(json.dumps({**r, "provenance": provenance}, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
        (out / name).write_bytes(body)
        outputs[name] = {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body), "records": len(records)}
    manifest = {"connector": "ssb_pxweb", "connector_version": __version__, "to": to, "retrieved_at": retrieved_at,
                "records": len(periods), "changes": len(changes), **facts, "licence": population.LICENCE, "outputs": outputs,
                "failures": failures, "ok": not failures}
    (out / REGIONS_MANIFEST).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


TABLES_FILE, VARIABLES_FILE, TABLES_MANIFEST = "tables.jsonl", "variables.jsonl", "ssb_tables.manifest.json"


def run_tables(out: Path, with_variables: list[str], retrieved_at: str | None = None, get=pxweb.ask) -> dict:
    """SSB's list of tables, and the variables and value codes of the tables named."""
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    tables, facts = catalogue.tables(get)
    known = {t["table"] for t in tables}
    variables = [v for table in with_variables for v in catalogue.variables(table, get)]
    failures = []
    if not tables:
        failures.append("no_tables")
    if len(tables) != facts["tables_stated_by_the_source"] or facts["rows_without_an_id"]:
        failures.append("count_differs_from_what_the_source_states")
    if len(known) != len(tables):
        failures.append("duplicate_ids")
    if any(table not in known for table in with_variables):
        failures.append("named_table_not_in_the_list")
    provenance = {"source": "ssb", "licence": population.LICENCE["claimed"], "licence_verified": population.LICENCE["verified"],
                  "attribution": population.LICENCE["attribution"], "retrieved_at": retrieved_at}
    outputs = {}
    out.mkdir(parents=True, exist_ok=True)
    for name, records in ((TABLES_FILE, tables), (VARIABLES_FILE, variables)):
        body = "".join(json.dumps({**r, "provenance": provenance}, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
        (out / name).write_bytes(body)
        outputs[name] = {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body), "records": len(records)}
    subjects: dict[str, int] = {}
    for table in tables:
        for label in {path[0]["label"] for path in table["paths"] if path}:
            subjects[label] = subjects.get(label, 0) + 1
    manifest = {
        "connector": "ssb_pxweb", "connector_version": __version__, "retrieved_at": retrieved_at, "tables": len(tables), **facts,
        "tables_by_top_subject": dict(sorted(subjects.items())),
        "tables_with_variables_read": {table: {v["variable"]: v["values"] for v in variables if v["table"] == table} for table in with_variables},
        "tables_named_and_not_in_the_list": sorted(set(with_variables) - known),
        "variables_note": "Value codes are read only for the tables named with --variables.",
        "licence": population.LICENCE, "outputs": outputs, "failures": failures, "ok": not failures,
    }
    (out / TABLES_MANIFEST).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


KEPT = {"population": (RECORDS_FILE, MANIFEST_FILE), "service-users": (USERS_FILE, USERS_MANIFEST), "accounts": (ACCOUNTS_FILE, ACCOUNTS_MANIFEST),
        "duty-indicators": (INDICATORS_FILE, INDICATORS_MANIFEST), "function-totals": (TOTALS_FILE, TOTALS_MANIFEST), "state-services": (STATE_FILE, STATE_MANIFEST)}


def _with_last_good(command: str, out: Path, kept: Path, on: str | None, ask) -> dict:
    """Ask SSB and keep the answer; or, when SSB cannot be read, use the last good one."""
    records, manifest_file = KEPT[command]
    try:
        manifest = ask()
    except Refused:
        raise
    except SourceError as error:
        try:
            manifest = last_good.use(kept, out, records, manifest_file, datetime.now(timezone.utc).date(), {"klass_date": on} if on else None)
        except last_good.NoLastGood as none:
            raise SourceError(f"{error}; and no earlier figures can be used: {none}") from error
        print(f"[figures] SSB could not be read, so {records} as it was read on {manifest['retrieved_at'][:10]} is used: {error}")
        return manifest
    if manifest["ok"] and (why := last_good.keep(out, kept, records, manifest_file)):
        print(f"[figures] {records} was not kept for a later build: {why}")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ssb_pxweb", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    pop = commands.add_parser("population", help="population by kommune and age, registered and projected")
    pop.add_argument("--out", type=Path, required=True)
    pop.add_argument("--date", type=_day, default=f"{date.today().year}-01-01",
                     help="kommune set (default: 1 January this year); the registered year is the newest the table has, no later than this")
    pop.add_argument("--alternatives", default=",".join(population.DEFAULT_ALTERNATIVES),
                     help="projection alternatives, comma separated (default: %(default)s)")
    pop.add_argument("--retrieved-at", type=_stamp)
    use = commands.add_parser("service-users", help="users of municipal services from KOSTRA tables, latest year")
    use.add_argument("--out", type=Path, required=True)
    use.add_argument("--date", type=_day, default=f"{date.today().year}-01-01", help="kommune set (default: 1 January this year)")
    use.add_argument("--retrieved-at", type=_stamp)
    acc = commands.add_parser("accounts", help="kommune accounts from KOSTRA: spending per service function and financing")
    acc.add_argument("--out", type=Path, required=True)
    acc.add_argument("--date", type=_day, default=f"{date.today().year}-01-01", help="kommune set (default: 1 January this year)")
    acc.add_argument("--retrieved-at", type=_stamp)
    ind = commands.add_parser("duty-indicators", help="KOSTRA cells that speak to a duty of the kommuner, latest year")
    ind.add_argument("--out", type=Path, required=True)
    ind.add_argument("--date", type=_day, default=f"{date.today().year}-01-01", help="kommune set (default: 1 January this year)")
    ind.add_argument("--retrieved-at", type=_stamp)
    tot = commands.add_parser("function-totals", help="the whole country's spending on every KOSTRA function, latest year")
    tot.add_argument("--out", type=Path, required=True)
    tot.add_argument("--retrieved-at", type=_stamp)
    sta = commands.add_parser("state-services", help="whom the state's own services reach, the state's staff, and the residents by age, for the whole country")
    sta.add_argument("--out", type=Path, required=True)
    sta.add_argument("--retrieved-at", type=_stamp)
    reg = commands.add_parser("regions", help="region codes with validity dates and changes, from Klass")
    reg.add_argument("--out", type=Path, required=True)
    reg.add_argument("--to", type=_day, default=date.today().isoformat(), help="last day to cover (default: today)")
    reg.add_argument("--retrieved-at", type=_stamp)
    cat = commands.add_parser("tables", help="SSB's list of tables, and the variables of the tables named")
    cat.add_argument("--out", type=Path, required=True)
    cat.add_argument("--variables", default=",".join(catalogue.DEFAULT_TABLES), help="tables whose variables and value codes are read (default: %(default)s)")
    cat.add_argument("--retrieved-at", type=_stamp)
    for keeps in (pop, use, acc, ind, tot, sta):
        keeps.add_argument("--last-good", type=Path, help="a folder that keeps the files of the last good run, for a run in which SSB cannot be read")
        keeps.add_argument("--shared", type=Path, help="a folder the commands of one build share, so that SSB is asked once for a table more than one of them needs")
    args = parser.parse_args(argv)
    if args.command == "population" and args.last_good and args.alternatives != pop.get_default("alternatives"):
        parser.error("--last-good keeps the default alternatives, so it does not go with --alternatives")
    get = together.Together(args.shared) if args.command in KEPT else pxweb.ask
    asks = {
        "regions": lambda: run_regions(args.out, args.to, args.retrieved_at),
        "tables": lambda: run_tables(args.out, [t for t in args.variables.split(",") if t], args.retrieved_at),
        "service-users": lambda: run_service_users(args.out, args.date, args.retrieved_at, get=get),
        "duty-indicators": lambda: run_duty_indicators(args.out, args.date, args.retrieved_at, get=get),
        "function-totals": lambda: run_function_totals(args.out, args.retrieved_at, get=get),
        "state-services": lambda: run_state_services(args.out, args.retrieved_at, get=get),
        "accounts": lambda: run_accounts(args.out, args.date, args.retrieved_at, get=get),
        "population": lambda: run_population(args.out, args.date, [a for a in args.alternatives.split(",") if a], args.retrieved_at, get=get),
    }
    try:
        if getattr(args, "last_good", None):
            manifest = _with_last_good(args.command, args.out, args.last_good, getattr(args, "date", None), asks[args.command])
        else:
            manifest = asks[args.command]()
    except SourceError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in manifest.items() if k != "licence"}, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
