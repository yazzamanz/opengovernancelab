"""The build basis of a service, put together for a reader or an AI agent: one object, and the same as a Markdown brief.

The step ``steps.buildbasis`` says what the build has for each service. Here the words are fetched: the sections in full,
the regulations, the rundskriv that name them, SSB's figures and the known systems. ``brief`` writes all of it as one text
a person can hand to a team or to an AI agent. It is the same text for every reader and is made by code from the
same object; no model is called. A service nobody has written a basis for gets a brief that says so and asks for the
rules to be written first, with sources, before anything is built.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Mapping
from typing import Any

from .api import BUILD_BASIS_TABLES, ApiError, _has_table, section_head

OPTIONAL = ("kostra_function", "rundskriv_comment")
PART_NB = {"definition": "Hva tjenesten er", "sections": "Lovtekst", "regulations": "Forskrifter", "guidance": "Rundskriv og veiledning", "rules": "Forretningsregler",
           "data_needed": "Data og registre", "process": "Saksgang", "costs": "Kostnad", "solutions": "Løsninger som finnes", "tests": "Testtilfeller med fasit"}
STATE_NB = {"have": "har", "partly": "delvis", "none_found": "ikke funnet", "missing": "mangler"}
KIND_NB = {"open_source": "åpen kildekode", "source_available": "koden er offentlig, lisensen er ikke lest", "shared_public": "felles offentlig løsning", "commercial": "kommersielt"}
ORIGIN_NB = {"official": "fasit fra {source}", "worked_out": "regnet ut av KI-en etter reglene"}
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
                 "generated_by": json.loads(r["basis"])["generated_by"] if r["basis"] else None, "review_status": r["review_status"],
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
    sections = [dict(s, roles=roles.get(s["id"], [])) for s in _in_order(db, 'SELECT s.id, s.number, s.title, s.text, s.document_id, d.title AS document_title, d.short_title AS document_short_title, '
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
            "solutions": [s for s in everything if s["place"] == "solution" and id_ in s["service_types"]],
            "shared_parts": [s for s in everything if s["place"] == "shared_part"], "catalogues": [s for s in everything if s["place"] == "catalogue"]}
    return {**data, "brief": brief(data)}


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
        out.append(f"[{order[b['source']]}]" + (f" § {b['section']}" if b.get("section") else "") + (f": {words}" if words else "") + gone)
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
            "8. Er noe uklart eller motstridende, stopp og spør. Listen over uenigheter og hull står under. Ikke finn på regler.", ""]
    return start + [
        "**Denne tjenesten kan ikke bygges ennå.** Ingen har skrevet ned forretningsreglene. Første oppdrag til en KI-agent eller et team er å skrive grunnlaget, ikke koden.", "",
        "1. Les lovteksten, forskriftene og veiledningen under.",
        f"2. Skriv reglene i samme format som mønstertjenesten: `build_basis/{slug(FIRST)}.json`.",
        "3. Gi hver regel en kilde, og ordrett sitat når kilden er en lov eller forskrift.",
        "4. Finn satser med dato, registrene dataene ligger i, og hvem som avgjør.",
        "5. Lag testtilfeller. Bruk offentlige regneeksempler som fasit der de finnes.",
        "6. Skriv ned det kildene er uenige om, og det du ikke fant. Ikke fyll hull med antakelser.",
        "7. La en fagperson lese grunnlaget før noe bygges.", ""]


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
    for r in b["rules"]:
        out += [f"### {r['id']} {r['title']} ({'person' if r['decided_by'] == 'person' else 'system'})", "", r["text"], ""]
        if r.get("formula"):
            out += [f"`{r['formula']}`", ""]
        out += [f"Kilde: {src(r)}", ""]
    out += ["## Saksgang", ""] + [f"{s['step']}. **{s['title']}** ({s['who']}). {s['does']} Regler: {', '.join(s['rules'])}." for s in b["process"]]
    out += ["", "## Dette avgjør mennesker", ""] + [f"- {x}" for x in b["human_decisions"]]
    out += ["", "## Personvern og krav til automatisering", ""] + [f"- {x['text']} Kilde: {src(x)}" for x in b["data_protection"]]
    out += ["", "## Der kildene er uenige", ""]
    for c in b["conflicts"]:
        out += [f"### {c['title']}", "", c["text"], "", f"Forslag fra KI: {c['suggestion']} Avgjøres av: {c['who_decides']} Kilde: {src(c)}", ""]
    out += ["## KI-ens innspill på tvers av kildene", ""] + [f"- **{i['title']}.** {i['text']} Kilde: {src(i)}" for i in b["insights"]]
    out += ["", "## Dette mangler", ""] + [f"- {m}" for m in b["missing"]]
    titles = {s["id"]: s["title"] for s in b["sources"]}
    out += ["", "## Testtilfeller", "", "| Id | Test | Gitt | Forventet | Fasit |", "|---|---|---|---|---|"]
    for t in b["tests"]:
        origin = ORIGIN_NB[t["origin"]].format(source=titles.get(t.get("source")))
        out.append("| " + " | ".join(_cell(c) for c in (t["id"], t["title"], f"`{json.dumps(t['given'], ensure_ascii=False)}`", f"`{json.dumps(t['expect'], ensure_ascii=False)}`", origin)) + " |")
    return out + [""]


def brief(data: Mapping[str, Any]) -> str:
    """The whole basis as one Markdown text."""
    b = data["basis"]
    out = [f"# {data['label']}: grunnlag for å bygge tjenesten", ""]
    if b:
        out += [f"> **Utkast fra KI, ikke validert.** Skrevet av {b['generated_by']['model']} {b['generated_by']['version']}. Ingen fagperson eller jurist har lest det. "
                f"{data['quotes'] - len(data['quotes_not_found'])} av {data['quotes']} sitater fra lov og forskrift er funnet ordrett i Lovdatas tekst i dette bygget.", ""]
    else:
        out += ["> **Utkast, ikke validert.** Satt sammen av et program fra det portalen har om tjenesten. Reglene er ikke skrevet ennå.", ""]
    out += _task(data) + ["## Hva vi har, og hva som mangler", "", "| Del | Status | Antall |", "|---|---|---|"]
    out += [f"| {PART_NB[p['part']]} | {STATE_NB[p['state']]} | {p['count'] if p['part'] != 'definition' else ''} |" for p in data["parts"]] + [""]
    if b:
        out += _basis_text(data)
    else:
        out += ["## Hva tjenesten er", "", f"{data['label']}. For: {data['recipients'] or 'ikke skrevet ned'}. Ytes av: {data['level']}.", "",
                f"Navnet, mottakerne og paragrafene er skrevet av KI ({data['service_type_generated_by']['model']} {data['service_type_generated_by']['version']}, {data['service_type_drafted']}). Ikke validert.", ""]
    out += ["## Kostnad", ""]
    if b:
        lost = {(q["source"], q["quote"]) for q in data["quotes_not_found"]}
        out += [f"- {c['text']}" + (f" Kilde: {_sources(b, c['basis'], lost)}" if c["basis"] else "") for c in b["costs"]]
    out += [f"- KOSTRA-funksjon {f['code']} {f['label']}: kommunene brukte {_number(round(f['net_operating_expenditure'] / 1000))} mill. kroner netto i {f['year']}. Tallet gjelder hele funksjonen, ikke bare denne tjenesten. Kilde: SSB, tabell 12367."
            for f in data["functions"]] or ([] if b else ["Ingen tall funnet."])
    listed = data["solutions"] + data["shared_parts"] + data["catalogues"]
    written = sorted({f"{s['generated_by']['model']} {s['generated_by']['version']}" for s in listed})
    out += ["", "## Løsninger som finnes", ""] + ([f"Utkast fra KI, ikke validert. Listen er skrevet av {', '.join(written)} og er ikke fullstendig.", ""] if listed else [])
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
        out += [s["text"] or "Teksten er ikke i datagrunnlaget."]
    out += ["", "## Forskrifter til paragrafene", ""] + ([f"- {r['title'] or r['id']} (`{r['id']}`)" for r in data["regulations"]] or ["Ingen funnet."])
    out += ["", "## Rundskriv og veiledning som nevner paragrafene", ""]
    seen = dict.fromkeys(f"- {g['issuer']}: {g['rundskriv_title'] or g['heading']}, «{g['heading']}»{' (' + g['last_changed'] + ')' if g['last_changed'] else ''}. {g['section_url']}" for g in data["guidance"])
    out += list(seen) or ["Ingen funnet i kildene portalen leser."]
    if b:
        out += ["", "## Kilder", ""]
        for n, s in enumerate(b["sources"], 1):
            out.append(f"[{n}] {s['title']}. {s['publisher']}{', ' + s['dated'] if s.get('dated') else ''}. {s.get('url') or s['document']}. Lest {s['read_on']}.{' ' + s['state_note'] if s.get('state_note') else ''}\n")
    return "\n".join(out).rstrip() + "\n"
