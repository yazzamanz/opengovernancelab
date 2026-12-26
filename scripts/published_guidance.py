#!/usr/bin/env python3
"""Makes published_circulars.jsonl and published_guides.jsonl in core/publish/sources: which circulars and guides the state has published, by title, day and address.

    python scripts/published_guidance.py --circulars rundskriv_list.jsonl --circulars-read-on 2026-12-25 --kudos kudos.csv --kudos-read-on 2026-12-25

Two lists go in, and nothing of what the documents themselves say:

- ``--circulars``  regjeringen.no's own list of the ministries' circulars, one JSON object per line with ``url``, ``title``, ``date``
                   (DD.MM.YYYY) and ``ministry``. The site turns programs in the cloud away, so the list is read where it answers.
- ``--kudos``      the open list of DFØ's collection Kudos (https://kudos.dfo.no/api/v0/documents/download/csv), as it comes. Of it are
                   taken the documents Kudos calls "Veileder" or "Retningslinjer", in Norwegian, whose owner is a ministry or in BODIES.

Documents from before FIRST_YEAR are left out: neither list says which of the old ones still hold. A document that stands in both
lists, or twice in Kudos, is taken once. A title that seems to name a private person is left out and counted.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import re
import sys
from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "core" / "connectors" / "kudos"))
from kudos.people import names_a_person  # noqa: E402

OUT = ROOT / "core" / "publish" / "sources"
FILES = {"regjeringen.no": "published_circulars.jsonl", "Kudos": "published_guides.jsonl"}
FIRST_YEAR = 2016
AI, BF, DF, ED, FI, FD, HO, JB, KL, KM, KU, KD, LM, NF, SD, UD = MINISTRIES = (
    "Arbeids- og inkluderingsdepartementet", "Barne- og familiedepartementet", "Digitaliserings- og forvaltningsdepartementet", "Energidepartementet", "Finansdepartementet", "Forsvarsdepartementet",
    "Helse- og omsorgsdepartementet", "Justis- og beredskapsdepartementet", "Klima- og miljødepartementet", "Kommunal- og distriktsdepartementet", "Kultur- og likestillingsdepartementet", "Kunnskapsdepartementet",
    "Landbruks- og matdepartementet", "Nærings- og fiskeridepartementet", "Samferdselsdepartementet", "Utenriksdepartementet")
# The state's bodies that guide others on the rules, by Kudos' names, and the ministry whose part of the state budget for 2026 they stand in
# (DFØ, statsregnskapet.no; read 25 December 2026). Hovedredningssentralen is paid over the chapter "Redningstjenesten". Research institutes, universities, kommuner and companies are not here.
BODIES = {
    "NAV Arbeids- og velferdsetaten": AI, "Integrerings- og mangfoldsdirektoratet": AI, "Arbeidstilsynet": AI,
    "Barne-, ungdoms, og familiedirektoratet": BF, "Digitaliseringsdirektoratet": DF, "Statsbygg": DF,
    "Norges vassdrags- og energidirektorat": ED, "Sokkeldirektoratet": ED, "Havindustritilsynet": ED,
    "Direktoratet for forvaltning og økonomistyring": FI, "Finanstilsynet": FI, "Skatteetaten": FI, "Statistisk sentralbyrå": FI, "Tolletaten": FI, "Regjeringsadvokaten": FI,
    "Forsvaret": FD, "Forsvarsmateriell": FD, "Forsvarsbygg": FD,
    "Helsedirektoratet": HO, "Direktoratet for strålevern og atomsikkerhet": HO, "Folkehelseinstituttet": HO, "Statens helsetilsyn": HO,
    "Politiet": JB, "Politiets sikkerhetstjeneste": JB, "Nasjonal sikkerhetsmyndighet": JB, "Direktoratet for samfunnssikkerhet og beredskap": JB, "Hovedredningssentralen": JB, "Utlendingsdirektoratet": JB,
    "Konfliktrådet": JB, "Advokattilsynet": JB,
    "Miljødirektoratet": KL, "Artsdatabanken": KL, "Riksantikvaren": KL, "Husbanken": KM, "Direktoratet for byggkvalitet": KM, "Distriktssenteret": KM, "Kartverket": KM,
    "Likestillings- og diskrimineringsombudet": KU, "Utdanningsdirektoratet": KD, "Direktoratet for høyere utdanning og kompetanse": KD, "De nasjonale forskningsetiske komiteene (FEK)": KD, "Statped": KD,
    "Statens lånekasse for utdanning": KD, "Mattilsynet": LM, "Landbruksdirektoratet": LM, "Sjøfartsdirektoratet": NF, "Fiskeridirektoratet": NF, "Kystverket": NF,
    "Statens vegvesen": SD, "Jernbanedirektoratet": SD, "Luftfartstilsynet": SD, "Norad": UD,
    "Sivilombudet": "Stortinget",   # chosen by Stortinget, and under no ministry: placed_by says so, and not that the budget does
}
OWNERS = {**{m: m for m in (*MINISTRIES, "Statsministerens kontor", "Stortinget")}, **BODIES}
KINDS = {"Veileder": "veileder", "Retningslinjer": "retningslinjer"}
# Statens vegvesen: "N for normaler, N-V eller V for veiledninger og R for retningslinjer", and "Vegnormalene er kravdokumenter"
# (vegvesen.no/fag/publikasjoner/handboker, read 25 December 2026). Kudos lists its normals as "Retningslinjer". A document is called a normal only when
# its own title gives an N number or calls it one; a proposal that was sent to the ministry is not a normal yet.
_NORMAL, _PROPOSED = re.compile(r"\bN\d{3}\b|: normal(?:er)?\b|\bvegnormal\b", re.I), re.compile(r"\bsendt til\b|\bhøring|\bveiled(?:er|ning)\b", re.I)
# How a law or a regulation is named in running text. Only these names are kept of a description, never its text.
_NAMES = re.compile(r"(?:[a-zæøå]+(?:-|s-) og )?[a-zæøå-]*(?:lov|forskrift)(?:en|a)s?\b|\bforskrift om [^.;:|()§]{4,160}", re.I)
NORWEGIAN = ("nb", "nn", "no")
KUDOS = "https://kudos.dfo.no/dokument/"
_ID = re.compile(r"/(id\d+)(?:[/?#]|$)")


def _said(text: str) -> str:
    return " ".join(text.split())


def _key(url: str | None) -> str | None:
    """What two addresses to one document have in common: at regjeringen.no the id, elsewhere the address."""
    if not url:
        return None
    found = _ID.search(url) if "regjeringen.no/" in url else None
    return found[1] if found else re.sub(r"^https?://(www\.)?", "", url).rstrip("/")


# Where the name of a regulation ends and the sentence goes on.
_GOES_ON = re.compile(r",? (?:skal|er|som|kan|må|bør|gjelder|gir|stiller|krever|oppdatert|vedtatt|fastsatt)\b.*", re.I)


def named(description: str) -> list[str]:
    """The names of laws and regulations in a description, as written, each once."""
    found = (_GOES_ON.sub("", _said(m[0])) for m in _NAMES.finditer(_said(description)))
    return list(dict.fromkeys(n for n in found if n.lower() not in ("loven", "lovens", "lova", "lovas", "forskriften", "forskriftens", "forskrifta", "forskriftas") and not names_a_person(n)))


def kind_of(kind: str, title: str, issuers: list[str]) -> str:
    return "normal" if "Statens vegvesen" in issuers and _NORMAL.search(title) and not _PROPOSED.search(title) else KINDS[kind]


def circulars(rows: Iterable[Mapping[str, Any]], read_on: str) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        day, month, year = r["date"].split(".")
        ministries = r["ministry"].split(", ")
        if strange := set(ministries) - set(MINISTRIES):
            raise SystemExit(f"a ministry this script does not know: {sorted(strange)}")
        found = _ID.search(r["url"])
        if not found:
            raise SystemExit(f"no id in {r['url']}")
        out.append({"id": f"regjeringen:{found[1]}", "title": _said(r["title"]), "kind": "rundskriv", "issuers": ministries, "published": f"{year}-{month}-{day}", "ministries": ministries,
                    "placed_by": "issuer", "url": r["url"], "publisher_url": r["url"], "listed_in": "regjeringen.no", "read_on": read_on})
    return out


def guides(rows: Iterable[Mapping[str, str]], read_on: str) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        if r["type"] not in KINDS or r["language"] not in NORWEGIAN:
            continue
        issuers = [o.strip().replace("\u2010", "-") for o in (r["owners"] or r["publishers"]).split("|")]
        known = [o for o in issuers if o in OWNERS]
        if not known:
            continue
        own = [o for o in known if o not in BODIES]   # a ministry among the owners is the one it stands with
        out.append({"id": f"kudos:{r['uuid']}", "title": _said(r["title"]), "kind": kind_of(r["type"], r["title"], issuers), "issuers": issuers, "published": r["publish_date"], "ministries": list(dict.fromkeys(OWNERS[o] for o in (own or known))),
                    "placed_by": "issuer" if own else "stortinget" if known == ["Sivilombudet"] else "budget", "url": KUDOS + r["uuid"], "publisher_url": r["external_public_url"] or None, "listed_in": "Kudos", "read_on": read_on, **({"names_in_description": names} if (names := named(r["abstract"])) else {})})
    return out


def chosen(rows: Iterable[dict[str, Any]]) -> tuple[list[dict[str, Any]], Counter[str]]:
    """The newest first, each document once. The counter says how many were left out, and why.

    Kudos often gives a page that lists many documents as a document's address at its publisher. So a shared address says that two rows are
    one document only when their titles are the same too, or when it is the address of a circular in regjeringen.no's own list."""
    rows = list(rows)
    listed = {_key(r["publisher_url"]) for r in rows if r["listed_in"] == "regjeringen.no"}
    left: Counter[str] = Counter()
    out, seen = [], set()
    for r in sorted(rows, key=lambda r: (r["listed_in"] == "regjeringen.no", r["published"], r["publisher_url"] is not None, r["id"]), reverse=True):
        at, title = _key(r["publisher_url"]), re.sub(r"\W+", " ", r["title"]).strip().casefold()
        same = {at} if at in listed else {(at, title), (tuple(r["issuers"]), title)} if at else {(tuple(r["issuers"]), title)}
        if r["published"] < str(FIRST_YEAR):
            left["older"] += 1
        elif same & seen:
            left["twice"] += 1
        elif names_a_person(r["title"]):
            left["seems to name a person"] += 1
        else:
            seen |= same
            out.append(r)
    return sorted(out, key=lambda r: (r["published"], r["id"]), reverse=True), left


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("--circulars", "--kudos"):
        parser.add_argument(name, type=Path, required=True)
        parser.add_argument(f"{name}-read-on", required=True, metavar="YYYY-MM-DD")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    csv.field_size_limit(10_000_000)
    body = args.kudos.read_bytes()
    text = (gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body).decode("utf-8-sig")
    lines = [json.loads(line) for line in args.circulars.read_text("utf-8").splitlines() if line.strip()]
    rows, left = chosen([*circulars(lines, args.circulars_read_on), *guides(csv.DictReader(io.StringIO(text), delimiter=";"), args.kudos_read_on)])
    for listed_in, name in FILES.items():
        (args.out / name).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows if r["listed_in"] == listed_in), "utf-8")
    print(json.dumps({"rows": len(rows), "by_list": Counter(r["listed_in"] for r in rows), "left_out": left, "by_ministry": Counter(r["ministries"][0] for r in rows).most_common()}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
