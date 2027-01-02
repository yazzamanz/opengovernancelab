"""The build basis of a service, put together for a reader or an AI agent: one object, and the same as a Markdown brief.

The step ``steps.buildbasis`` says what the build has for each service. Here the words are fetched: the sections in full,
the regulations, the rundskriv that name them, SSB's figures and the known systems. ``brief`` writes all of it as one text
a person can hand to a team or to an AI agent. It is the same text for every reader and is made by code from the
same object; no model is called. A service nobody has written a basis for gets a brief that says so and asks for the
rules to be written first, with sources, before anything is built.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Mapping
from typing import Any

from ogl_ontology.services.build_basis import LEGAL, document_id
from ogl_ontology.services.compliance import FORMAT, WHAT, check_record, fingerprint, for_a_person, kinds_of, seal, sources_of, stops_of

from .api import BUILD_BASIS_TABLES, ApiError, _has_table, section_head
from .modeltext import day_nb

OPTIONAL = ("kostra_function", "rundskriv_comment")
PART_NB = {"definition": "Hva tjenesten er", "sections": "Lovtekst", "regulations": "Forskrifter", "guidance": "Rundskriv og veiledning", "rules": "Forretningsregler",
           "data_needed": "Data og registre", "process": "Saksgang", "costs": "Kostnad", "solutions": "Løsninger som finnes", "tests": "Testtilfeller med fasit"}
STATE_NB = {"have": "har", "partly": "delvis", "none_found": "ikke funnet", "missing": "mangler"}
KIND_NB = {"open_source": "åpen kildekode", "source_available": "koden er offentlig, lisensen er ikke lest", "shared_public": "felles offentlig løsning", "commercial": "kommersielt"}
ORIGIN_NB = {"official": "fasit fra {source}", "worked_out": "regnet ut av KI-en etter reglene"}
OUTSIDE_NB = {"other_matter": "gjelder en annen sak eller tjeneste", "organisation": "plikt for kommunen som ikke kan sjekkes i én sak", "other_body": "gjelder et annet organ",
              "data_protection": "står under personvern", "wording": "innledning eller overskrift, ikke et krav"}
FIRST = "service_type:redusert-foreldrebetaling-i-barnehage"   # the one to follow as a pattern


def tables(db: sqlite3.Connection) -> tuple[str, ...]:
    return BUILD_BASIS_TABLES + tuple(t for t in OPTIONAL if _has_table(db, t))


def has(db: sqlite3.Connection) -> None:
    if not _has_table(db, "service_build_basis"):
        raise ApiError(404, "this build has no build basis for services")


def slug(id_: str) -> str:
    return id_.removeprefix("service_type:")


def _solutions(db: sqlite3.Connection) -> list[dict[str, Any]]:
    return [dict(r, service_types=json.loads(r["service_types"]), generated_by=json.loads(r["generated_by"])) for r in map(dict, db.execute('SELECT * FROM "service_solution" ORDER BY place, ordinal'))]


def overview(db: sqlite3.Connection) -> dict[str, Any]:
    """Every service with the parts we have and miss, and every known system and catalogue."""
    labels = {r["id"]: r for r in map(dict, db.execute('SELECT id, label, level, generated_by, drafted FROM "service_type"'))}
    services = [{"id": r["service_type_id"], "label": labels[r["service_type_id"]]["label"], "level": labels[r["service_type_id"]]["level"], "parts": json.loads(r["parts"]),
                 "has_basis": r["basis"] is not None, "quotes": r["quotes"], "quotes_not_found": len(json.loads(r["quotes_not_found"])),
                 "generated_by": json.loads(r["generated_by"]) if r["generated_by"] else None, "written_on": r["written_on"], "review_status": r["review_status"],
                 "service_type_generated_by": json.loads(labels[r["service_type_id"]]["generated_by"]), "service_type_drafted": labels[r["service_type_id"]]["drafted"]}
                for r in map(dict, db.execute('SELECT * FROM "service_build_basis" ORDER BY service_type_id'))]
    everything = _solutions(db)
    return {"services": services, **{name: [s for s in everything if s["place"] == place] for name, place in (("solutions", "solution"), ("shared_parts", "shared_part"), ("catalogues", "catalogue"))}}


def _in_order(db: sqlite3.Connection, sql: str, ids: list[str]) -> list[dict[str, Any]]:
    found = {r["id"]: r for r in map(dict, db.execute(sql.format(", ".join("?" * len(ids))), ids))} if ids else {}
    return [found[i] for i in ids if i in found]


def whole(db: sqlite3.Connection, id_: str) -> dict[str, Any] | None:
    """Everything the build has for building one service, with the brief; None when there is no such service."""
    row = db.execute('SELECT b.*, t.label, t.level, t.recipients, t.generated_by AS type_by, t.drafted FROM "service_build_basis" AS b JOIN "service_type" AS t ON t.id = b.service_type_id WHERE b.service_type_id = ?', (id_,)).fetchone()
    if row is None:
        return None
    row = dict(row)
    roles: dict[str, list[str]] = {}
    for b in map(dict, db.execute('SELECT section_id, role FROM "service_type_basis" WHERE service_type_id = ? ORDER BY ordinal', (id_,))):
        if b["section_id"] and b["role"] not in roles.setdefault(b["section_id"], []):
            roles[b["section_id"]].append(b["role"])
    section_ids = json.loads(row["section_ids"])
    sections = [dict(s, roles=roles.get(s["id"], []), text_version=fingerprint(s["text"])) for s in _in_order(db, 'SELECT s.id, s.number, s.title, s.text, s.lovdata_url, s.document_id, d.title AS document_title, d.short_title AS document_short_title, '
                                                                             'd.in_force_state FROM "section" AS s JOIN "document" AS d ON d.id = s.document_id WHERE s.id IN ({})', section_ids)]
    regulations = _in_order(db, 'SELECT id, title, short_title FROM "document" WHERE id IN ({})', json.loads(row["regulation_ids"]))
    guidance = []
    if _has_table(db, "rundskriv_comment") and section_ids:
        marks = ", ".join("?" * len(section_ids))
        guidance = [dict(r) for r in db.execute(f'SELECT section_id, issuer, rundskriv_title, document_kind, heading, section_url, last_changed, link_class, comment_characters FROM "rundskriv_comment" '
                                                f'WHERE section_id IN ({marks}) ORDER BY issuer, rundskriv_title, id', section_ids)]
    everything = _solutions(db)
    basis = json.loads(row["basis"]) if row["basis"] else None
    data = {"id": id_, "label": row["label"], "level": row["level"], "recipients": row["recipients"], "service_type_generated_by": json.loads(row["type_by"]), "service_type_drafted": row["drafted"], "review_status": row["review_status"], "parts": json.loads(row["parts"]),
            "sections": sections, "regulations": regulations, "guidance": guidance, "functions": json.loads(row["functions"]), "basis": basis,
            "quotes": row["quotes"], "quotes_not_found": json.loads(row["quotes_not_found"]),
            "requirements_not_placed": json.loads(row["requirements_not_placed"]), "basis_version": fingerprint(basis) if basis else None,
            "solutions": [s for s in everything if s["place"] == "solution" and id_ in s["service_types"]],
            "shared_parts": [s for s in everything if s["place"] == "shared_part"], "catalogues": [s for s in everything if s["place"] == "catalogue"]}
    if basis:
        named: dict[str, list[str]] = {}
        for s in basis["sources"]:
            if s["kind"] in LEGAL:
                named.setdefault(document_id(s["document"]), []).append(s["id"])
        for s in sections:
            s["sources"] = named.get(s["document_id"], [])
        data["log"] = {"kinds": [{"rule": r, "kinds": k} for r, k in kinds_of(basis).items()], "stops": stops_of(basis)}
        data["fields"] = field_types(basis["tests"])
        data["answer_shapes"] = answer_shapes(basis["tests"])
    return {**data, "brief": brief(data)}


_WORD = re.compile(r"[a-z][a-z0-9_]*")   # a word the format gives a meaning, not a day, a sentence or an id from a case
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
TYPE_NB = {"boolean": "ja/nei", "number": "tall", "date": "dato", "text": "tekst", "list": "liste", "object": "objekt", "null": "kan være `null`"}


def _type(value: Any) -> str:
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, str):
        return "date" if _DAY.fullmatch(value) else "text"
    return "null" if value is None else "number" if isinstance(value, (int, float)) else "list" if isinstance(value, list) else "object"


def field_types(tests: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """What every field of a test holds, as the tests themselves have it: one row for each kind, side and field, with the words an answer uses."""
    seen: dict[tuple[str, str, str], list[str]] = {}
    words: dict[tuple[str, str, str], list[str]] = {}
    for t in tests:
        for side in ("given", "expect"):
            for name, value in t[side].items():
                types = seen.setdefault((t["kind"], side, name), [])
                if _type(value) not in types:
                    types.append(_type(value))
                for w in value if isinstance(value, list) else [value]:
                    if side == "expect" and isinstance(w, str) and _WORD.fullmatch(w) and w not in words.setdefault((t["kind"], side, name), []):
                        words[t["kind"], side, name].append(w)
    order = list(TYPE_NB)
    always = {kind: set.intersection(*(set(t["given"]) for t in tests if t["kind"] == kind)) for kind in {t["kind"] for t in tests}}
    return [{"kind": k, "side": side, "field": name, "types": sorted(types, key=order.index), **({"sometimes": True} if side == "given" and name not in always[k] else {}), **({"words": words[k, side, name]} if words.get((k, side, name)) else {})}
            for (k, side, name), types in sorted(seen.items(), key=lambda x: (x[0][0], x[0][1] != "given"))]


def answer_shapes(tests: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The kinds whose answers do not always have the same fields: which value of which field gives which answer fields.

    ``field`` is the one given field that settles it, or null when none does; then the rows are the sets of fields an answer can have."""
    out = []
    for kind in dict.fromkeys(t["kind"] for t in tests):
        cases = [t for t in tests if t["kind"] == kind]
        whole = [t for t in cases if set(t["expect"]) != {"waits_for"}]   # waits_for stands alone in every kind that has it
        waits = len(whole) < len(cases)
        shapes = list(dict.fromkeys(tuple(t["expect"]) for t in sorted(whole, key=lambda t: -len(t["expect"]))))
        if len({frozenset(s) for s in shapes}) < 2:
            if waits:
                out.append({"kind": kind, "waits_for_alone": True, "field": None, "rows": []})
            continue
        field, rows = None, []
        for name in whole[0]["given"]:
            values: dict[str, set[frozenset[str]]] = {}
            for t in whole:
                values.setdefault(json.dumps(t["given"].get(name)), set()).add(frozenset(t["expect"]))
            if all(name in t["given"] and isinstance(t["given"][name], (str, bool)) for t in whole) and all(len(v) == 1 for v in values.values()):
                field = name
                break
        for t in whole:
            row = {"value": t["given"][field] if field else None, "answers": list(t["expect"]), **({"given": [g for g in t["given"] if g != field]} if field else {})}
            same = next((r for r in rows if r["value"] == row["value"] and set(r["answers"]) == set(row["answers"])), None)
            if same is None:
                rows.append(row)
            elif field:
                same["given"] += [g for g in row["given"] if g not in same["given"]]
        out.append({"kind": kind, "waits_for_alone": waits, "field": field, "rows": rows})
    return out


def _shape_lines(tests: list[Mapping[str, Any]]) -> list[str]:
    shapes = answer_shapes(tests)
    if not shapes:
        return ["Hvert svar har alltid alle feltene over, og ingen andre."]
    names = lambda fields: ", ".join(f"`{f}`" for f in fields) or "ingen"   # noqa: E731
    out = ["Et svar har alltid alle feltene over, og ingen andre, med disse unntakene:", ""]
    alone = [s["kind"] for s in shapes if s["waits_for_alone"]]
    if alone:
        out.append(f"- Mangler det noe, er `waits_for` det eneste feltet i svaret. Det gjelder {names(alone)}.")
    for s in (s for s in shapes if s["rows"]):
        if s["field"]:
            out.append(f"- `{s['kind']}`: `{s['field']}` bestemmer feltene.")
            out += [f"  - `{json.dumps(r['value'], ensure_ascii=False).strip(chr(34))}`. Gitt i tillegg: {names(r['given'])}. Svar: {names(r['answers'])}." for r in s["rows"]]
        else:
            out.append(f"- `{s['kind']}`: svaret har ett av disse settene: " + "; eller ".join(names(r["answers"]) for r in s["rows"]) + ".")
    return out


def _number(value: float | int) -> str:
    text = f"{value:,.2f}".rstrip("0").rstrip(".") if isinstance(value, float) else f"{value:,}"
    return text.replace(",", " ").replace(".", ",")


def _cell(text: Any) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def _document(s: Mapping[str, Any]) -> str:
    return s["document_short_title"] or s["document_title"] or s["document_id"]


def _sources(basis: Mapping[str, Any], rests_on: list[Mapping[str, Any]], lost: set[tuple[str, str]]) -> str:
    """The sources of one claim: a law with its section and words, any other source by its number in the list at the end."""
    order = {s["id"]: n for n, s in enumerate(basis["sources"], 1)}
    out = []
    for b in rests_on:
        words = f"«{b['quote']}»" if b.get("quote") else b.get("note") or ""
        gone = " **Sitatet står ikke lenger i paragrafen. Les den på nytt.**" if (b["source"], b.get("quote", "")) in lost else ""
        out.append(f"[{order[b['source']]}]" + (f" {section_head(b['section'])}" if b.get("section") else "") + (f": {words}" if words else "") + gone)
    return "; ".join(out)


def _task(data: Mapping[str, Any]) -> list[str]:
    start = ["## Oppdraget", ""]
    if data["basis"]:
        return start + [
            "Du er en KI-agent eller et team som skal lage en prototype av tjenesten. Alt du trenger for å begynne, står under.", "",
            "1. Bygg regnemotoren først. Hver regel har et nummer. Bruk nummeret i koden, så en jurist kan finne igjen regelen.",
            "2. Legg satsene inn som data med datoer, ikke i koden.",
            "3. Kjør alle testtilfellene. Alle må gi riktig svar før du lager skjermbilder.",
            "4. Send saken til en saksbehandler der regelen sier det. Ikke la systemet avgjøre skjønn.",
            "5. Bruk bare syntetiske personer. Ikke koble til ekte registre i en prototype.",
            "6. Vis regnestykket og kilden for hvert vedtak.",
            "7. Se på løsningene som finnes før du bygger nytt.",
            "8. Er kildene tause, bruk valgene V1, V2 og videre i en prototype, og vis i løsningen at det er et valg. Er noe annet uklart, skriv det ned og spør den som ga deg oppdraget. Ikke finn på regler.",
            "9. Skriv ned det du manglet i grunnlaget, så det kan rettes.",
            "10. La systemet skrive en samsvarslogg for hver sak, slik det står under «Samsvarsloggen». En annen agent enn deg skal kontrollere den.",
            "11. Grunnlaget sier hva et brev må ha med, men har ikke ferdig tekst. Skriv teksten selv, på bokmål og kort, og merk den som et utkast. Er en dag ikke kjent når brevet skrives, for eksempel dagen det kommer fram, så skriv regelen («tre uker fra du fikk brevet»), ikke en dato.", ""]
    return start + [
        "**Denne tjenesten kan ikke bygges ennå.** Ingen har skrevet ned forretningsreglene. Første oppdrag til en KI-agent eller et team er å skrive grunnlaget, ikke koden.", "",
        "1. Les lovteksten, forskriftene og veiledningen under.",
        f"2. Skriv reglene i samme format som mønstertjenesten: `build_basis/{slug(FIRST)}.json`.",
        "3. Gi hver regel en kilde, og ordrett sitat når kilden er en lov eller forskrift.",
        "4. Finn satser med dato, registrene dataene ligger i, og hvem som avgjør.",
        "5. Lag testtilfeller. Bruk offentlige regneeksempler som fasit der de finnes. Prøv å bryte hver regel: gir en feil i regelen fortsatt riktig svar på alle testene, mangler det en test.",
        "6. Skriv feltene i søknaden, statusene i en sak, innholdet i brevet, hvem som skal uttale seg, det kommunen selv må bestemme, og eksempeldata, også for feil og manglende svar.",
        "7. Skriv ned det kildene er uenige om, og det du ikke fant. Må en prototype velge noe der kildene er tause, skriv valget, grunnen og hvem som avgjør.",
        "8. La en fagperson lese grunnlaget før noe bygges.", ""]


def _lookup_rows(groups: list[Mapping[str, Any]]) -> list[str]:
    """A plain list of values, or a table with one column for each thing the rows say beyond their name. An empty cell means that the row does not say."""
    columns = list(dict.fromkeys(k for g in groups for k in g if k not in ("value", "label", "codes")))
    if not columns:
        return [f"- `{g['value']}`: {g['label']}" + (f" ({len(g['codes'])}). Kommunenummer: {', '.join(g['codes'])}" if g.get("codes") else "") for g in groups]
    if any(g.get("codes") for g in groups):
        columns.append("codes")
    told = lambda g, k: "" if k not in g else g[k] if isinstance(g[k], str) else json.dumps(g[k], ensure_ascii=False)   # noqa: E731
    return ["| `value` | Navn | " + " | ".join(f"`{k}`" for k in columns) + " |", "|---" * (len(columns) + 2) + "|"] + [
        "| " + " | ".join(_cell(c) for c in (f"`{g['value']}`", g["label"], *(told(g, k) for k in columns))) + " |" for g in groups]


def _basis_text(data: Mapping[str, Any]) -> list[str]:
    b = data["basis"]
    lost = {(q["source"], q["quote"]) for q in data["quotes_not_found"]}
    src = lambda item: _sources(b, item["basis"], lost)   # noqa: E731
    d = b["definition"]
    out = ["## Hva tjenesten er", "", b["summary"], "", f"- **Formål:** {d['purpose']}", f"- **Hvem får den:** {d['recipients']}", f"- **Starter når:** {d['starts_when']}",
           f"- **Slutter med:** {d['ends_with']}", f"- **Ikke med:** {d['not_included']}", "", "## Ord", ""]
    out += [f"- **{t['term']}:** {t['meaning']} Kilde: {src(t)}" for t in b["terms"]] + ["", "## Satser", "", "| Sats | Id | Verdi | Enhet | Gjelder | Kilde |", "|---|---|---|---|---|---|"]
    for p in b["parameters"]:
        for v in p["values"]:
            when = (f"fra {v['from']}" if v.get("from") else "alltid") + (f" til {v['to']}" if v.get("to") else "")
            out.append("| " + " | ".join(_cell(c) for c in (p["label"], f"`{p['id']}`", _number(v["value"]), p["unit"], when, src(p))) + " |")
    out += ["", "## Data tjenesten trenger", ""]
    out += [f"- **{x['label']}.** Hentes fra: {x['from_where']}. Tilgang: {x['access'].rstrip('.')}. Brukes i {', '.join(x['used_by'])}. Kilde: {src(x)}" for x in b["data_needed"]]
    out += ["", "## Forretningsregler", "", "Reglene står i den rekkefølgen de brukes. «System» betyr at regelen kan kjøres automatisk. «Person» betyr at en saksbehandler avgjør.", ""]
    facts = next((x["label"] for x in b["lookups"] if x["id"] == "needed_facts"), None)
    if facts:
        out += [f"**Les også tabellen «{facts}» under «Oppslag» før du skriver regnemotoren.** Den sier hvilke opplysninger hvert spørsmål trenger, i hvilken rekkefølge vilkårene prøves, og hva svaret kan være.", ""]
    for r in b["rules"]:
        out += [f"### {r['id']} {r['title']} ({'person' if r['decided_by'] == 'person' else 'system'})", "", r["text"], ""]
        if r.get("formula"):
            out += [f"`{r['formula']}`", ""]
        out += [f"Kilde: {src(r)}", "", f"Kontroll: {r['control']['ask']}" + (f" Systemet må vise: {', '.join(f'`{e}`' for e in r['control']['evidence'])}." if r["control"]["evidence"] else "")
                + (" Fristen kontrolleres mot datoen i `done_on`." if r["control"].get("on_time") else ""), "", f"Tester: {', '.join(t['id'] for t in b['tests'] if r['id'] in t['rules']) or 'ingen. Regelen prøves bare med kontrollen.'}", ""]
    out += _requirements(data) + ["## Saksgang", ""] + [f"{s['step']}. **{s['title']}** ({s['who']}). {s['does']} Regler: {', '.join(s['rules'])}." for s in b["process"]]
    out += ["", "## Søknaden", "", "| Felt | Id | Type | Må fylles ut | Hentes fra | Regler | Merk |", "|---|---|---|---|---|---|---|"]
    out += ["| " + " | ".join(_cell(c) for c in (f["label"], f"`{f['id']}`", f["type"], "ja" if f["required"] else "nei", f["filled_from"], ", ".join(f["rules"]), f.get("note") or "")) + " |" for f in b["application"]]
    label = {s["id"]: s["label"] for s in b["statuses"]}
    out += ["", "## Statusene i en sak", "", "| Status | Id | Hvem | Hva skjer | Kan gå til |", "|---|---|---|---|---|"]
    out += ["| " + " | ".join(_cell(c) for c in (s["label"], f"`{s['id']}`", s["who"], s["does"], ", ".join(label[n] for n in s["next"]) or "slutt")) + " |" for s in b["statuses"]]
    out += ["", "En sak har én status om gangen. Gjelder to ting samtidig, for eksempel at hjelpen er i gang mens en klage behandles, kan klagen føres som en egen sak som viser til vedtaket. Da sier begge statusene det som er sant. "
            "Mangler det en vei i tabellen, for eksempel når noen trekker saken, kan et menneske flytte den og skrive hvorfor. (Forslag fra KI.)"]
    out += ["", "## Brevet", ""] + [f"- {'Må med' if x['required'] else 'Når det passer'}: {x['text']} Kilde: {src(x)}" for x in b["letter"]]
    if b["statements"]:
        out += ["", "## Hvem som skal uttale seg", "", "| Hvem | Id | Må høres | Når | Frist | Om hva | Regler | Kilde |", "|---|---|---|---|---|---|---|---|"]
        out += ["| " + " | ".join(_cell(c) for c in (x["who"], f"`{x['id']}`", "ja" if x["required"] else "nei", x["when"], x["deadline"], x["asks_about"], ", ".join(x["rules"]), src(x))) + " |" for x in b["statements"]]
    if b["local_settings"]:
        out += ["", "## Dette må kommunen selv bestemme", "", "Legg dette inn som innstillinger per kommune, med dato, ikke i koden.", ""]
        out += [f"- **{x['label']}** (`{x['id']}`, {'må settes før start' if x['needed'] else 'kan settes'}). Til kommunen har bestemt: {x['default']} Brukes i {', '.join(x['rules'])}. Kilde: {src(x)}" for x in b["local_settings"]]
    out += ["", "## Dette avgjør mennesker", ""] + [f"- {x}" for x in b["human_decisions"]]
    out += ["", "## Personvern og krav til automatisering", ""] + [f"- {x['text']} Kilde: {src(x)}" for x in b["data_protection"]]
    out += ["", "## Der kildene er uenige", ""]
    for c in b["conflicts"]:
        out += [f"### {c['title']}", "", c["text"], "", f"Forslag fra KI: {c['suggestion']} Avgjøres av: {c['who_decides']} Kilde: {src(c)}", ""]
    out += ["## Valg en prototype kan bruke", "", "Kildene sier ikke noe om dette. Valgene er KI-ens forslag, ikke regler. De må avgjøres før tjenesten brukes på ordentlig.", ""]
    out += [f"- **{c['id']} {c['title']}.** {c['choice']} Hvorfor: {c['because']} Avgjøres av: {c['who_decides']} Gjelder {', '.join(c['rules'])}." for c in b["choices"]] + [""]
    out += ["## KI-ens innspill på tvers av kildene", ""] + [f"- **{i['title']}.** {i['text']} Kilde: {src(i)}" for i in b["insights"]]
    out += ["", "## Dette mangler", ""] + [f"- {m}" for m in b["missing"]]
    titles = {s["id"]: s["title"] for s in b["sources"]}
    out += ["", "## Oppslag", ""] if b["lookups"] else [""]
    for x in b["lookups"]:
        out += [f"### {x['label']} (`{x['id']}`, per {x['as_of']})", ""] + ([x["text"], ""] if x["text"] else []) + _lookup_rows(x["groups"]) + ["", f"Kilde: {src(x)}", ""]
    out += ["## Eksempeldata", "", "Alt er oppdiktet. Bruk disse svarene i stedet for ekte registre.", ""]
    for x in b["sample_data"]:
        whose = "Formatet følger utgiverens spesifikasjon." if x["format"] == "official" else ""
        out += [f"### {x['system']}: {x['case']}", "", f"{x['means']} {whose}".strip(), "", "```json", json.dumps({"request": x["request"], "response": x["response"]}, ensure_ascii=False), "```", "", f"Kilde: {src(x)}", ""]
    out += ["## Feltene i testene", ""] + [f"- `{x['field']}`: {x['means']}" for x in b["test_format"]]
    if b.get("test_words"):
        out += ["", "## Ordene i testene", "", "Feltene og verdiene i testene, på norsk.", ""] + [f"- `{w['word']}`: {w['says']}" for w in b["test_words"]]
    fields = field_types(b["tests"])
    by_one = {s["kind"] for s in answer_shapes(b["tests"]) if s["field"]}   # the list below says which fields these have
    told = lambda kind, side: "; ".join(f"`{f['field']}` ({', '.join([TYPE_NB[t] for t in f['types']] + ['ikke alltid med'] * (f.get('sometimes', False) and kind not in by_one))})" + (": " + ", ".join(f"`{w}`" for w in f["words"]) if f.get("words") else "")
                                   for f in fields if (f["kind"], f["side"]) == (kind, side))   # noqa: E731
    out += ["", "## Typen til hvert felt", "", "Talt opp fra testene. «ja/nei» er `true` og `false` i JSON. Et felt som er «tekst» og har verdiene `yes` og `no`, er tekst. "
            "Etter kolon står ordene testene bruker i svaret. Står et annet ord under «Ordene i testene» eller i et oppslag, kan det også være svaret.", ""]
    out += [f"- `{k}`. Gitt: {told(k, 'given') or 'ingenting'}. Svar: {told(k, 'expect')}." for k in dict.fromkeys(f["kind"] for f in fields)]
    out += ["", "### Felt som ikke alltid er med", ""] + _shape_lines(b["tests"])
    out += ["", "## Testtilfeller", "", "`kind` sier hvilken regel testen prøver, og hvilke felt den har.", "", "| Id | Test | `kind` | Gitt | Forventet | Fasit | Regler |", "|---|---|---|---|---|---|---|"]
    for t in b["tests"]:
        origin = ORIGIN_NB[t["origin"]].format(source=titles.get(t.get("source")))
        out.append("| " + " | ".join(_cell(c) for c in (t["id"], t["title"], f"`{t['kind']}`", f"`{json.dumps(t['given'], ensure_ascii=False)}`", f"`{json.dumps(t['expect'], ensure_ascii=False)}`", origin, ", ".join(t["rules"]))) + " |")
    return out + [""] + _log(data)


def _requirements(data: Mapping[str, Any]) -> list[str]:
    """What the sources require, each with the rules that carry it or why none does."""
    b, order = data["basis"], {s["id"]: n for n, s in enumerate(data["basis"]["sources"], 1)}
    out = ["## Krav i kildene", "", "Hver setning med et ord som «skal», «må» eller «senest» i paragrafene grunnlaget viser til, og det rundskriv, veiledere og håndbøker krever. "
           "Fra lov står ordene i loven. Fra andre kilder står KI-ens korte versjon først og så kildens egne ord. Er de uenige, gjelder kilden.", "", "| Kilde | Krav | Regler |", "|---|---|---|"]
    for q in b["requirements"]:
        where = f"[{order[q['source']]}]" + (f" {section_head(q['section'])}" if q.get("section") else "")
        out.append(f"| {where} | {_cell(q.get('quote') or q['says'] + ''.join(f' «{w}»' for w in q.get('words', [])))} | {', '.join(q['rules']) if q.get('rules') else 'Utenfor: ' + OUTSIDE_NB[q['outside']]} |")
    if data["requirements_not_placed"]:
        out += ["", "**Disse setningene i loven er ikke plassert ennå. Les dem før du bygger:**", ""] + [f"- {x['sentence']} (`{x['section_id']}`)" for x in data["requirements_not_placed"]]
    return out + [""]


LOG_DAY = "2027-01-15"   # the day of the example in the log
_PERSON = re.compile(r"(^|_)person(_|$)")   # an answer that names a person as the one who takes over
SIGNED = {"navn": "Sæther", "sum": 147.62, "timer": 37.0}   # letters outside English, a decimal and a whole number, for trying the fingerprint


def example_record(data: Mapping[str, Any]) -> dict[str, Any] | None:
    """One whole record made from this basis, with its true fingerprint, that the check finds nothing wrong with."""
    b = data["basis"]
    versions = {(s["document_id"], str(s["number"]).replace(" ", "").lower()): s["text_version"] for s in data["sections"]}
    documents = {s["id"]: document_id(s["document"]) for s in b["sources"] if s["kind"] in LEGAL}

    def cited(source: Mapping[str, str]) -> dict[str, str]:
        text = versions.get((documents.get(source["source"]), source.get("section", "").lower()))
        return {**source, **({"text": text} if text else {})}

    fallback = None
    for rule in (r for r in b["rules"] if r["decided_by"] == "system"):
        step = next((s for s in b["process"] if rule["id"] in s["rules"]), None)
        for test in b["tests"]:
            if step is None or rule["id"] not in test["rules"] or "waits_for" in test["expect"] or for_a_person(test["expect"]):
                continue
            known = {**test["given"], **test["expect"]}
            used = {"rule": rule["id"], "result": "applied", "decided_by": "system", "calculation": 0, "facts": ["navnet på en opplysning"],
                    "evidence": {e: known.get(e, "det systemet viser") for e in rule["control"]["evidence"]}, "basis": [cited(x) for x in sources_of(b, rule, LOG_DAY)]}
            rest = [{"rule": r, "result": "not_relevant", "reason": "Skriv her hvorfor regelen ikke gjelder saken."} for r in dict.fromkeys(step["rules"]) if r != rule["id"]]
            record = seal({
                "record_format": FORMAT, "id": "SYNTETISK-SAK-1", "system": {"name": "navnet på systemet", "version": "1.0"}, "service_type": data["id"], "basis_version": data["basis_version"], "happened_on": LOG_DAY,
                "steps": [step["step"]], "rules": [used, *rest], "calculations": [{"kind": test["kind"], "given": test["given"], "result": test["expect"]}],
                "facts": [{"name": "navnet på en opplysning", "from": "registeret eller personen den kom fra", "fetched_on": LOG_DAY}]}, None)
            fallback = fallback or record
            if not check_record(data, record):
                return record
    return fallback


def _log(data: Mapping[str, Any]) -> list[str]:
    """The compliance log a system must write, with one record made from this basis, and what the check looks for."""
    b, record = data["basis"], example_record(data)
    stops, kinds = ", ".join(f"`{w}`" for w in stops_of(b)), kinds_of(b)
    people = ", ".join(f"`{k}`: `{v}`" for k, v in dict.fromkeys((k, v) for t in b["tests"] for k, v in t["expect"].items() if isinstance(v, str) and _PERSON.search(v)))
    other = [{"rule": "R00", "result": "sent_to_person", "decided_by": "system", "calculation": 0, "facts": [], "evidence": {"en opplysning som ikke er kjent": None}, "basis": ["som over"]},
             {"rule": "R00", "result": "applied", "decided_by": "person", "role": "saksbehandler", "reason": "Skriv begrunnelsen her.", "calculation": 0, "facts": [], "evidence": {}, "basis": ["som over"]}]
    return ["## Samsvarsloggen", "", "Systemet skriver én post for hver gang noe avgjøres, regnes ut eller sendes. Posten sier hvilke regler som er brukt, hvilken paragraf som ligger bak, hvilke opplysninger som er brukt, "
            "hva som gikk inn i regnestykket og hva som kom ut, og hvem som avgjorde. Prosjektets kontroll leser loggen, regner alt ut på nytt og skriver samsvarsrapporten. Systemet kontrollerer altså ikke seg selv.", "",
            "**En grønn rapport beviser ikke at loven er fulgt.** Den viser at sakene følger reglene i dette grunnlaget, og reglene er ikke validert av en fagperson.", "",
            "- `id` er saken. En sak kan ha mange poster. Loggen er én fil for hele systemet, med postene i den rekkefølgen de ble skrevet.",
            "- `steps` er stegene i saksgangen posten gjelder. Alle reglene i stegene skal være med. En post kan også ha regler fra andre steg, for eksempel når et menneske svarer på noe fra et tidligere steg.",
            "- `result` er `applied` når regelen er brukt, `not_relevant` når den ikke gjelder saken, `waiting` når den gjelder, men ikke er nådd eller gjort ennå (for de to trengs bare `reason`), og `sent_to_person` når systemet stoppet og sendte saken videre. Før en regel som er `waiting` på nytt i en senere post når den er gjort. Rapporten viser hvilke som fortsatt gjenstår.",
            "- `decided_by` er `system` eller `person`. For `person` skal `role` og `reason` være med. Skriv rollen, aldri navnet.",
            "- Når et menneske treffer vedtaket eller godkjenner en sum, føres det med `decided_by`: `person` på regelen vedtaket bygger på, også når regelen er merket «System». «System» betyr at regelen kan kjøres automatisk, ikke at den må det. "
            "Har et menneske bare gitt én av opplysningene, og systemet regnet resten, er det `system`, og `from` under `facts` sier hvilken rolle som ga opplysningen.",
            "- Sier et svar at et menneske må avgjøre (`handled_by` er `person`, eller en verdi er `person_judges`), skal regelen være `sent_to_person` til mennesket har svart. Skriv en ny post når svaret er der."
            + (f" I denne tjenesten sier disse svarene at et menneske tar over: {people}. Viser flere regler til samme svar, er det regelen mennesket skal svare på, som er `sent_to_person`. De andre er `applied`." if people else ""),
            "- `basis` er kildene bak regelen med samme `source` og `section` som i grunnlaget. Vis bare til regler som gjaldt den dagen. `text` er `text_version` fra paragrafen i JSON-filen, så det synes hvilken utgave av loven systemet brukte. "
            "I JSON-filen har hver paragraf `sources`, som er navnet på kilden i grunnlaget. En kilde uten paragraf skal ikke ha `section` eller `text`.",
            "- `calculation` er nummeret i `calculations`, fra 0, eller en liste når regelen trenger flere. `kind`, `given` og `result` har samme form som testene over. Tabellen under sier hvilke regler som må ha et regnestykke, og hvilke `kind` de kan vise til.",
            "- `evidence` er det kontrollen av regelen ber systemet vise. Har navnet samme navn som et felt i regnestykket, brukes verdien derfra. De andre navnene er noe systemet selv må ha skrevet ned i saken, for eksempel dagen et brev ble sendt. "
            "Navn som slutter på `_on` er en dato, og navn som slutter på `_at` er en dag eller et klokkeslett. Resten er kort tekst, tall, ja/nei eller en liste. Viser regelen til flere regnestykker, er verdien en liste i samme rekkefølge. "
            "En tom liste er et svar, og brukes også når noe ikke trengtes eller ikke fantes. Er det ikke gjort ennå, er regelen `waiting`. `null` godtas bare for et felt som også mangler i regnestykket, fordi det ikke er kjent eller ikke trengs.",
            f"- Er {stops} `false` i et svar, skal steget ikke gjøres. Sett `stopped` til `true` på regelen." if stops else "- Ingen svar i denne tjenesten stopper et steg. `stopped` trengs ikke.",
            "- `hash` er SHA-256 av posten uten `hash`, skrevet som JSON i UTF-8 med nøklene i alfabetisk rekkefølge, uten mellomrom, med æ, ø og å som de er (ikke `\\u00e6`), desimaltall med punktum og så få sifre som mulig, og hele tall uten desimaler. "
            f"Prøv med denne: `{json.dumps(SIGNED, ensure_ascii=False)}` blir `{json.dumps({**SIGNED, 'timer': 37}, ensure_ascii=False, separators=(',', ':'))}` og gir `{fingerprint(SIGNED)}`.",
            "- `previous` er `hash` fra posten før i loggen, også når den gjelder en annen sak. Den første posten har `null`. Da synes det hvis én post er endret eller fjernet. Den som kan skrive hele loggen på nytt, kan skjule en endring. Lagre derfor den siste `hash` hver dag et sted systemet ikke kan skrive.",
            "- `basis_version` står øverst i JSON-filen. Loggen skal ikke ha navn eller fødselsnummer. Den kan ha inntekt og annet om en person, så den blir i kommunen. Rapporten har ikke tallene fra sakene, unntatt der et svar er feil.", "",
            "### Hvilke regnestykker hver regel viser til", "", "| Regel | `kind` | Må ha regnestykke |", "|---|---|---|"] + [
            f"| {r['id']} | {', '.join(f'`{k}`' for k in kinds.get(r['id'], [])) or 'ingen'} | {'ja' if r['id'] in kinds and r['decided_by'] == 'system' else 'nei'} |" for r in b["rules"]] + [
            ""] + (["### En hel post", "", "Denne posten er laget av et av testtilfellene. `hash` er riktig, så den kan brukes til å prøve din egen kode.", "", "```json", json.dumps(record, ensure_ascii=False, indent=1), "```", ""] if record else []) + [
            "En regel som sendes til et menneske, og en regel et menneske har avgjort, ser slik ut:", "", "```json", json.dumps(other, ensure_ascii=False, indent=1), "```", "",
            "Kontrollen kan finne dette:", ""] + [f"- `{code}` ({'brudd' if grade == 'breach' else 'ikke vist'}): {words}." for code, (grade, words) in WHAT.items()] + [""]


def _wrote(rows: list[Mapping[str, Any]]) -> str:
    """The models that wrote the rows, each with its version and the day."""
    return "; ".join(sorted({f"{r['generated_by']['model']} {r['generated_by']['version']}, {day_nb(r['written_on'])}" + (f", endret av KI {day_nb(r['edited_on'])}" if r.get("edited_on") else "") for r in rows}))


def brief(data: Mapping[str, Any]) -> str:
    """The whole basis as one Markdown text."""
    b = data["basis"]
    out = [f"# {data['label']}: grunnlag for å bygge tjenesten", ""]
    if b:
        out += [f"> **Utkast fra KI, ikke validert.** Skrevet av {_wrote([b])}. Ingen fagperson eller jurist har lest det. "
                f"{data['quotes'] - len(data['quotes_not_found'])} av {data['quotes']} sitater fra lov og forskrift er funnet ordrett i Lovdatas tekst i dette bygget.", ""]
    else:
        out += ["> **Utkast, ikke validert.** Satt sammen av et program fra det portalen har om tjenesten. Reglene er ikke skrevet ennå.", ""]
    out += _task(data) + ["## Hva vi har, og hva som mangler", "", "| Del | Status | Antall |", "|---|---|---|"]
    out += [f"| {PART_NB[p['part']]} | {STATE_NB[p['state']]} | {p['count'] if p['part'] != 'definition' else ''} |" for p in data["parts"]] + [""]
    if b:
        out += _basis_text(data)
    else:
        out += ["## Hva tjenesten er", "", f"{data['label']}. For: {data['recipients'] or 'ikke skrevet ned'}. Ytes av: {data['level']}.", "",
                f"Navnet, mottakerne og paragrafene er skrevet av KI ({data['service_type_generated_by']['model']} {data['service_type_generated_by']['version']}, {day_nb(data['service_type_drafted'])}). Ikke validert.", ""]
    out += ["## Kostnad", ""]
    if b:
        lost = {(q["source"], q["quote"]) for q in data["quotes_not_found"]}
        out += [f"- {c['text']}" + (f" Kilde: {_sources(b, c['basis'], lost)}" if c["basis"] else "") for c in b["costs"]]
    out += [f"- KOSTRA-funksjon {f['code']} {f['label']}: kommunene brukte {_number(round(f['net_operating_expenditure'] / 1000))} mill. kroner netto i {f['year']}. Tallet gjelder hele funksjonen, ikke bare denne tjenesten. Kilde: SSB, tabell 12367."
            for f in data["functions"]] or ([] if b else ["Ingen tall funnet."])
    listed = data["solutions"] + data["shared_parts"] + data["catalogues"]
    out += ["", "## Løsninger som finnes", ""] + ([f"Utkast fra KI, ikke validert. Listen er skrevet av {_wrote(listed)} og er ikke fullstendig.", ""] if listed else [])
    out += [f"- **{s['title']}** ({s['owner']}, {KIND_NB[s['kind']]}{', ' + s['licence'] if s['licence'] else ''}). {s['does']}{' ' + s['note'] if s['note'] else ''} {s['url']}" for s in data["solutions"]] or ["Ingen funnet ennå. Det betyr ikke at det ikke finnes noen."]
    if b and b.get("in_use"):
        out += ["", b["in_use"]["text"], ""] + [f"- {name}: {n} kommuner" for name, n in b["in_use"]["counted"]]
    out += ["", "Byggeklosser alle tjenester kan bruke:", ""] + [f"- **{s['title']}** ({s['owner']}). {s['does']} {s['url']}" for s in data["shared_parts"]]
    out += ["", "Kataloger å lete videre i:", ""] + [f"- **{s['title']}** ({s['owner']}, {s['country']}). {s['does']}{' ' + s['note'] if s['note'] else ''} {s['url']}" for s in data["catalogues"]]
    out += ["", "## Lovteksten", "", "Ordrett fra Lovdatas åpne filer."]
    for s in data["sections"]:
        out += ["", f"### {_document(s)} {section_head(s['number'])}" + (f" {s['title']}" if s["title"] and not s["title"].startswith("§") else ""), ""]
        if s["in_force_state"] == "not_in_force":
            out += ["**Ikke satt i kraft.**", ""]
        out += [s["text"] or "Teksten er ikke i dataene våre."] + (["", f"Adresse: {s['lovdata_url']}"] if s["lovdata_url"] else [])
    out += ["", "## Forskrifter til paragrafene", ""] + ([f"- {r['title'] or r['id']} (`{r['id']}`)" for r in data["regulations"]] or ["Ingen funnet."])
    out += ["", "## Rundskriv og veiledning som nevner paragrafene", ""]
    seen = dict.fromkeys(f"- {g['issuer']}: {g['rundskriv_title'] or g['heading']}, «{g['heading']}»{' (' + g['last_changed'] + ')' if g['last_changed'] else ''}. {g['section_url']}" for g in data["guidance"])
    out += list(seen) or ["Ingen funnet i kildene portalen leser." + (" De KI-en har lest, står i kildelisten under." if b else "")]
    if b:
        out += ["", "## Kilder", ""]
        for n, s in enumerate(b["sources"], 1):
            out.append(f"[{n}] {s['title']}. {s['publisher']}{', ' + s['dated'] if s.get('dated') else ''}. {s.get('url') or s['document']}. Lest {s['read_on']}.{' ' + s['state_note'] if s.get('state_note') else ''}\n")
    return "\n".join(out).rstrip() + "\n"
