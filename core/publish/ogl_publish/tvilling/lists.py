"""``six.json`` and ``win.json``: errors in the rules, forms, bills, ministries, the simulator, the lab, and the details a window shows for each."""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any
from urllib.parse import urljoin

from ..ministrybrief import grounds, rests_on
from .common import Files, Source, key, tail
from .rules import short_ministries
from .texts import FORMS_IN_A_FILE, PORTAL, Documents

FAULT_TYPES = ("henvisning", "navn", "ordlyd", "tall", "instruks", "logikk")
SMALL_WORDS = {"i", "og", "for", "av", "på", "til", "as", "sf", "hf"}
OWN, KS, GITHUB, FORM_SOLUTION, OTHER = range(5)  # the sorts of solutions, in the order the page lists them
KS_OVERVIEW = "https://ksdigital.no/wp-content/uploads/2026/08/Offentlig-Oversikt-over-avtaler-og-pakobling.xlsx"
CATALOGUES = [["KS Digitals tjenester", "https://ksdigital.no/tjenestene/"], ["KS på GitHub", "https://github.com/ks-no"], ["Felles datakatalog", "https://data.norge.no/"],
              ["Oversikt over hva kommunene bruker (KS)", KS_OVERVIEW]]
# The groups of work_hours by the page's own names for them.
WORK = {"food": "food", "homes": "building", "care": "care", "learn": "learning", "things": "goods", "rest": "rest"}


def _from_capitals(name: str | None) -> str:
    """The forms' register writes the owners in capitals."""
    if not name:
        return "Ikke oppgitt"
    if name.isupper():
        name = re.sub(r"[^\W\d_]+", lambda m: m[0].lower() if m[0].lower() in SMALL_WORDS else m[0], name.title())
    return name[:1].upper() + name[1:]


def _pick(row: dict[str, Any], *names: str) -> list[Any]:
    return [row[name] for name in names]


def _open_faults(source: Source) -> list[dict[str, Any]]:
    return [fault for fault in source.read("rule_faults.json") if fault["state"] == "open"]


def _bills(source: Source) -> list[dict[str, Any]]:
    return source.read("pending_bills.json")["bills"] if source.has("pending_bills.json") else []


def _bill_rows(source: Source) -> list[list[Any]]:
    """A bill's row in six.json: title, reference, events, may_concern_kommuner, url, state, committee."""
    read = _committee_read(source)
    return [[b["title"], b["reference"], [_pick(e, "code", "date", "step") for e in b["events"]], *_pick(b, "may_concern_kommuner", "url", "state"), _committee(b, read)]
            for b in _bills(source)]


def _committee_read(source: Source) -> bool:
    return source.has("pending_bills.json") and bool(source.read("pending_bills.json").get("committee_read"))


def _committee(bill: dict[str, Any], read: bool) -> str | None:
    """The committee's name; "" when Stortinget names none; None when the build did not read the committee at all (issue #1364)."""
    return (bill.get("committee") or "") if read else None


def _faults(source: Source) -> list[list[Any]]:
    short = short_ministries(source)
    ministry = lambda name: next((i for i, s in enumerate(short) if name and name.lower().startswith(s.lower())), -1)  # noqa: E731
    return [[f["title"], f["place"], FAULT_TYPES.index(f["type"]), f["weight"], ministry((f["responsible"] or [""])[0]), f["quote"], f["wrong_nb"], f["why_nb"], f["fix_nb"],
             (f["fix"] or {}).get("from"), (f["fix"] or {}).get("to"), f["url"], f["document_id"], f["source_kind"]] for f in _open_faults(source)]


def _on_the_web(sources: list[list[str]]) -> list[list[str]]:
    """The sources of a decision with full addresses: a figure of the build has the portal's own ``#departementer/…``, which /tvilling/ cannot open (issue #1312)."""
    return [[publisher, title, urljoin(PORTAL, url)] for publisher, title, url in sources]


def _grounds(said: dict[str, Any] | None, brief: dict[str, Any]) -> list[list[Any]]:
    """What a sentence of a ministry's brief rests on, in words and with full addresses (issue #1367)."""
    return [[statement, publisher, title, urljoin(PORTAL, url)] for statement, publisher, title, url in grounds(said, brief)]


def _ministries(source: Source) -> list[dict[str, Any]]:
    names, out = source.pyramid["ministries"], []
    for _, m in source.each("ministry"):
        budget = m.get("budget")
        if not budget:
            continue
        name = (m.get("staff") or {}).get("ministry") or m["lines"][0]["ministry"]
        brief = m.get("brief") or {}
        out.append({"d": names.index(name) if name in names else -1, "n": name, "b": budget["before"], "w": budget["now"], "g": [_pick(g, "group", "before", "now") for g in budget["groups"]],
                    "c": [_pick(c, "chapter", "chapter_title", "before", "now", "url") for c in budget["chapters"]], "f": (m.get("staff") or {}).get("fte") or {},
                    "a": [[a["title"], a["document_url"], (a["conclusions"] or [{"text": ""}])[0]["text"]] for a in m["audits"]], "h": (brief.get("headline") or {}).get("text"), "hs": _grounds(brief.get("headline"), brief),
                    "on": brief.get("edited_on") or brief.get("written_on"), "by": brief.get("generated_by"),
                    "k": [[d["title"], d["when"], (d.get("why") or {}).get("text", ""), [_pick(o, "title", "field", "gives", "costs") for o in d["options"]], _on_the_web(rests_on(d, brief)), _grounds(d.get("why"), brief)]
                          for d in brief.get("decisions", [])],
                    "ap": budget["apart"]})
    return out


def _simulator(source: Source) -> dict[str, Any]:
    """Only what the model reads and the page shows, so that the file is not fetched with the rest of simulator.json."""
    s = source.read("simulator.json")
    few = lambda row, names: {name: row[name] for name in names}  # noqa: E731
    return {"figures": [few(f, ("key", "value")) for f in s["figures"]],
            "assumptions": [{**few(a, ("title", "text")), "values": [few(v, ("key", "value")) for v in a["values"]]} for a in s["assumptions"]],
            "ages": s["ages"], "weather": s["weather"], "fish": s["fish"], "budget": {"groups": s["budget"]["groups"]}, "oil": {"forecast": s["oil"]["forecast"]},
            "plans": [few(p, ("about", "code", "id", "text", "title", "question")) for p in s["plans"]],
            "events": [{**few(e, ("event", "title", "question", "gains", "loses", "decide", "year", "spread")),
                        "known": [[k["text"], [_pick(link, "words", "url") for link in k["links"]]] for k in e["known"]][:2]} for e in s["events"]]}


def _lab(source: Source) -> dict[str, Any]:
    case = source.read("lab_cases.json")[0]
    return {"q": case["question"], "t": case["title"],
            "laws": [[law["document_short_title"] or law["document_title"], law["section_number"], law["section_title"], law["quote"], (law.get("change") or {}).get("words"),
                      *_pick(law, "pro", "con", "effect", "protects", "document_id", "role")] for law in case["laws"]]}


def _work_years(source: Source) -> dict[str, float] | None:
    """All årsverk in Norway (thousands, SSB 09174) and the year, as the simulator read them; None in a build without them."""
    if not source.has("simulator.json"):
        return None
    found = next((f for f in source.read("simulator.json")["figures"] if f["key"] == "work_years" and f.get("value") is not None), None)
    return found and {str(found["year"]): found["value"]}


def _hours(source: Source) -> dict[str, Any]:
    """Hours of paid work a week for each resident, for every year SSB has.

    With them, for one year SSB has both: all hours worked (million, the groups added up to SSB's total) and all årsverk (thousand), both from table 09174, so that the
    page can turn hours a week into årsverk (issue #1316). Where either is missing, neither is written and the page does not offer the picture.
    """
    all_groups = source.read("service_use.json")["hours"]["groups"]
    groups = {g["id"]: g["hours_a_week"] for g in all_groups}
    years = sorted(set.intersection(*(set(groups[g]) for g in WORK.values())))
    out = {"from": int(years[0]), "to": int(years[-1]), "per": {name: [groups[g][year] for year in years] for name, g in WORK.items()},
           "note": "SSB 09174 (timeverk etter næring) og 05803 (folketall). Timer betalt arbeid per innbygger i uken."}
    fte = _work_years(source)
    year = next(iter(fte), None) if fte else None
    if year is not None and all(year in g.get("million_hours", {}) for g in all_groups):
        out |= {"hours": {year: round(sum(g["million_hours"][year] for g in all_groups), 1)}, "fte": fte}
    return out


def write_six(files: Files, source: Source, roles: dict[str, dict[str, Any]], solutions: list[list[Any]]) -> None:
    forms = [[f["title"], _from_capitals(f["owner_name"]), *_pick(f, "hours_per_year", "submissions_per_year", "minutes_electronic", "paper_share_pct", "medium", "purpose", "register_page"),
              len(f["reuses"] or []), f["approved_on"], f["web_address"]] for f in source.read("forms.json")]
    who = [[[name for name, _ in r["a"]], r["u"], r["kn"] or (["Kan ikke klages på"] if r["no"] else []), r["tn"], int(any(row[1] for row in r["k"]))]
           for r in (roles[s["id"]] for s in source.service_types)]
    bills = _bill_rows(source)
    files.write("six.json", {"feil": _faults(source), "skjema": forms, "bills": bills, "dept": _ministries(source), "sim": _simulator(source), "lab": _lab(source), "sol": solutions,
                             "cat": CATALOGUES, "hours": _hours(source), "ro": who})


# --- win.json

def _basis(b: dict[str, Any]) -> list[Any]:
    """A section, a document or a source, as every list of the window has it: ``[document, number, title, section, name, address]``."""
    name = b.get("document_short_title") or b.get("document_title")
    if b.get("document_id"):
        return [key(b["document_id"]), b.get("section_number"), b.get("section_title"), tail(b.get("section_id")), name, None]
    source = b["source"] if isinstance(b.get("source"), dict) else {}
    return [None, b.get("section_number"), b.get("section_title"), tail(b.get("section_id")), name or b.get("title") or ": ".join(x for x in (source.get("publisher"), source.get("title")) if x),
            b.get("url") or source.get("url")]


def _answer(answer: dict[str, Any] | None) -> list[Any] | None:
    return answer and [answer["text"], [[*_basis(p), p["quote"]] for p in answer["passages"]], answer["state"]]


def _named(values: list[Any], *names: str) -> list[str]:
    return [v if isinstance(v, str) else next((v[name] for name in names if v.get(name)), "") for v in values]


def _repeal(repeal: dict[str, Any] | None) -> list[Any] | None:
    """``[the act that repeals, its number, the words, the day it is in force from or null, their address or null]``. A program found it, and nobody has checked it."""
    return repeal and [repeal["act_short_title"] or re.sub(r"([^\W\d_]{5})\.$", r"\1", repeal["act_title"]), repeal["act_id"].replace("law:", "lov/").replace("forskrift:", "forskrift/"), repeal["words"], repeal["act_in_force_on"], repeal["lovdata_url"]]


def _forms(source: Source, drawn_of: dict[str, int]) -> list[dict[str, Any]]:
    links = defaultdict(list)
    for link in source.read("form_links.json"):  # a basis that is not in the data has the name the register writes, its address at Lovdata and the repeal a program found (issue #1306)
        ours = link["to_document_short_title"] or link["to_document_title"]
        links[link["form_id"]].append([link["to_document_id"] and key(link["to_document_id"]), link["section_number"], None,
                                       tail(link["to_id"]) if link["to_kind"] == "section" else None, ours or link.get("title_as_written") or link.get("reference_as_written") or link["to_document_id"],
                                       None if ours else link.get("target_url"), *([] if ours else [_repeal(link.get("repeal"))])])
    return [{"id": f["id"].split(":")[-1], "no": f["number"], "ask": f["asks_for"], "askw": f["asks_for_as_written"], "att": f["attachments"], "attw": f["attachments_as_written"],
             "who": f["audience_note"], "org": f["organisation_forms"], "ind": _named(f["industries"], "title"), "lang": f["languages"], "mp": f["minutes_paper"],
             "occ": [[o["kind"], o["application"] or o["event"], o["note"], o["gives"], o["times_per_year"], _named(o["deadlines"], "text", "name")] for o in f["occasions"]],
             "re": f["reuses"], "units": f["units_stated"], "pur": f["purposes"], "law": links[f["id"]], "pv": drawn_of.get(f["id"]), "api": f["source_uri"]} for f in source.read("forms.json")]


def _service(service: dict[str, Any], source: Source, appeal: dict[str, Any], drawn_of: dict[str, int], solutions: list[dict[str, Any]], demo: str | None, role: dict[str, Any], basis: bool = False) -> dict[str, Any]:
    """``bb`` is 1 when ``has_basis`` in ``build_basis.json`` says the service has a basis to build from, an AI draft (issue #1421)."""
    slug, state, description = service["id"].split(":")[1], service.get("state"), service["description"] or {}
    pages = source.read(f"service_pages/{slug}.json") if source.has(f"service_pages/{slug}.json") else []
    purpose = service.get("purpose")
    return {
        "id": slug, "res": service.get("result") or (purpose if isinstance(purpose, str) else None), "st": [state["body"], state["ministry"]] if state else None,
        "txt": [[p["text"], [_basis(s) for s in p["sections"]], p["source"].get("url") if isinstance(p["source"], dict) else None] for p in description.get("passages", [])],
        "law": [[*_basis(b), b["role"], b.get("fit_note")] for b in service["legal_basis"]],
        "app": [[_answer(r["body"]), _answer(r["deadline"]), _answer(r["send_to"]), r["no_appeal"] and (r["no_appeal"].get("text") if isinstance(r["no_appeal"], dict) else str(r["no_appeal"]))]
                for r in appeal.get("rules", []) if any((r[k] or {}).get("text") for k in ("body", "deadline", "send_to"))],
        "pg": [_pick(p, "kommune", "title", "url") for p in pages], "src": [_pick(s, "title", "url", "source") for s in service.get("sources") or [] if s.get("url")], "kom": service["kommuner_with_a_form"],
        "reg": [[*_pick(r, "title", "authority_name", "catalogue_page"), drawn_of.get(r["id"])] for r in service["registered_services"] or []],
        "sys": [i for i, s in enumerate(solutions) if service["id"] in s["service_types"]], "ks": [], "demo": demo, "by": service["drafted"], "ro": role, "bb": int(basis)}


def _sort(row: list[Any]) -> int:
    ref, owner, address = row[4], row[2] or "", row[6] or ""
    return KS if ref == "ks" or "KS Digital" in owner and "github.com" not in address else GITHUB if "github.com" in address else {"demo": OWN, "form": FORM_SOLUTION}.get(ref, OTHER)


def _solutions(source: Source, services: list[dict[str, Any]], systems: list[dict[str, Any]], demos: dict[str, Any], drawn: list[dict[str, Any]], shared: dict[str, Any]) -> tuple[list[list[Any]], list[dict[str, Any]]]:
    """``[name, sort, owner, services, where its details are, place there, address, fields, kommuner that use it, note]``. ``shared`` is the pack's part from KS, or empty."""
    slug_at = {s["id"]: i for i, s in enumerate(services)}
    slugs = lambda ids: sorted(slug_at[i] for i in ids if i in slug_at)  # noqa: E731
    rows = [[d["t"], OWN, "Laget av KI", [i for i, s in enumerate(services) if s["demo"] == name], "demo", name, f"{PORTAL}demo/{name}/", None, None, None] for name, d in demos.items()]
    seen: dict[tuple[int, str], list[Any]] = {}
    for i, service in enumerate(services):
        for title, owner, _, picture in service["reg"]:
            if picture is not None:
                row = seen.setdefault((picture, title), [title, FORM_SOLUTION, (owner or "Ikke oppgitt").replace(" follo ", " Follo "), [], "form", picture, drawn[picture]["u"], drawn[picture]["n"], None, None])
                if i not in row[3]:
                    row[3].append(i)
    rows += seen.values()
    for i, system in enumerate(systems):
        rows.append([system["title"], OTHER, system["owner"], [n for n, s in enumerate(services) if i in s["sys"]], "sys", i, system["url"], None, None, None])
    at = {code: i for i, code in enumerate(source.kommune_codes)}
    for used in shared.get("used", []):  # what each kommune has told KS that it uses
        kommuner = sorted(at[code] for code in used["kommuner"] if code in at)
        row = next((r for r in rows if r[4] == "sys" and r[0].lower() == used["title"].lower()), None)
        if row is None:
            systems.append({"title": used["title"], "owner": used["owner"], "does": f"Fagsystem kommuner har oppgitt for {', '.join(used['for'])}.", "note": f"Lest i KS Digitals oversikt over avtaler og påkobling, {shared['edition']}.",
                            "url": used["url"] or KS_OVERVIEW, "kind": "commercial", "licence": None, "country": None, "checked_on": shared["read_on"]})
            row = [used["title"], OTHER, used["owner"], [], "sys", len(systems) - 1, systems[-1]["url"], None, None, None]
            rows.append(row)
        row[3], row[8], row[9] = sorted({*row[3], *slugs(used["services"])}), kommuner, ", ".join(used["for"])
    for i, service in enumerate(shared.get("catalogue", [])):
        rows.append([service["title"], KS, "KS Digital", slugs(service["services"]), "ks", i, service["url"], None, None, "Under utvikling" if service["being_made"] else None])
    for row in rows:
        row[1] = _sort(row)
    rows.sort(key=lambda row: (row[1], row[0].lower(), row[6] or ""))
    for i, service in enumerate(services):
        service["sys"] = [row[5] for row in rows if row[4] == "sys" and i in row[3]]
        service["ks"] = [row[5] for row in rows if row[4] == "ks" and i in row[3]]
    return rows, [{"t": s["title"], "d": s["text"], "u": s["url"], "dev": s["being_made"]} for s in shared.get("catalogue", [])]


def with_basis(source: Source) -> set[str]:
    """The services ``build_basis.json`` says have a basis to build from (``has_basis``), and no other: the page never guesses one (issue #1421)."""
    return {s["id"] for s in source.read("build_basis.json")["services"] if s["has_basis"] is True}


def write_win(files: Files, source: Source, documents: Documents, roles: dict[str, dict[str, Any]], shard: dict[str, int], drawn: list[dict[str, Any]], drawn_of: dict[str, int], pack: dict[str, Any]) -> list[list[Any]]:
    """Writes the details, and returns the solutions as rows for ``six.json``."""
    built, appeals, basis = source.read("build_basis.json")["solutions"], source.read("service_appeals.json"), with_basis(source)
    prototypes = {p["service_type_id"]: p for p in source.read("service_prototypes.json")}
    demo_of = {service: p["path"].split("/")[1] for service, p in prototypes.items()}
    services = [_service(s, source, appeals.get(s["id"]) or {}, drawn_of, built, demo_of.get(s["id"]), roles[s["id"]], s["id"] in basis) for s in source.service_types]
    systems = [{name: s[name] for name in ("title", "owner", "does", "note", "url", "kind", "licence", "country", "checked_on")} for s in built]
    demos = {demo_of[i]: {"t": p["title_nb"], "s": p["service_type_label"], "g": p["gaps_nb"], "q": p["open_nb"], "n": p["now"], "on": p["written_on"], "by": p["generated_by"]} for i, p in prototypes.items()}
    solutions, shared = _solutions(source, services, systems, demos, drawn, pack.get("ks") or {})
    faults = [[[[a["title"], a["place"], a["quote"], a["url"], key(a["document_id"]) if a.get("document_id") else None, tail(a.get("section_id"))] for a in f["against"]],
               f["against_note_nb"], f["amendment_nb"], f["coming_nb"], bool(f["checked_by"]), f["responsible"], tail(f["section_id"]), f["publisher"], f["written_on"], f["held_on"], f["basis"],
               (f["harm"] or {}).get("kind"), f["mentions_kommune"]] for f in _open_faults(source)]
    bills = [[[_pick(d, "text", "url") for d in b["documents"]], b["laws"], b["kommune_words"], b["service_words"]] for b in _bills(source)]
    files.write("win.json", {"shard": shard, "forms": _forms(source, drawn_of), "per": FORMS_IN_A_FILE, "tj": services, "sys": systems, "ks": shared, "demo": demos, "feil": faults, "bills": bills,
                             "sup": {k: rows[:6] for k, rows in documents.supervisors.items()}})
    return solutions
