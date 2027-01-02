"""``org.json`` and who does what on each service: every public body, and the part it has in each rule and service.

What the laws say of supervision is read by a program (``supervisors.py``), and who a service is for is found by the words of its own line. Neither is checked by anybody.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterator
from typing import Any
from urllib.parse import urlparse

from .common import FORM, GUIDANCE, KINDS, Source, key, tail
from .rules import eu_flow
from .texts import Documents

# One body under several names in the sources, by the name in small letters.
SAME = {
    "organ i nav": "Nav", "arbeids- og velferdsetaten": "Nav", "arbeids- og velferdsdirektoratet": "Nav", "nav arbeids- og velferdsetaten": "Nav",
    "bufdir": "Bufdir", "bufdir (barne-, ungdoms- og familiedirektoratet)": "Bufdir", "barne-, ungdoms, og familiedirektoratet": "Bufdir", "barne-, ungdoms- og familiedirektoratet": "Bufdir",
    "lånekassens klagenemnd": "Lånekassens klagenemnd", "statens lånekasse for utdanning": "Lånekassen",
    "kommunen selv": "Kommunen", "kommunens egen klagenemnd": "Klagenemnd i kommunen", "klagenemnd i kommunen eller fylket": "Klagenemnd i kommunen", "klagenemnd i fylket": "Klagenemnd i fylkeskommunen",
    "kommunal- og moderniseringsdepartementet": "Kommunal- og distriktsdepartementet", "miljøverndepartementet": "Klima- og miljødepartementet",
    "direktoratet for samfunnssikkerhet og beredskap (dsb)": "Direktoratet for samfunnssikkerhet og beredskap",
    "norges vassdrags- og energidirektorat (nve)": "Norges vassdrags- og energidirektorat",
    "registerenheten i brønnøysund": "Brønnøysundregistrene", "statens kartverk": "Kartverket", "nasjonal sikkerhetsmyndighet (nsm)": "Nasjonal sikkerhetsmyndighet",
    "helsenorge (helsedirektoratet og norsk helsenett)": "Helsedirektoratet", "de nasjonale forskningsetiske komiteene (fek)": "De nasjonale forskningsetiske komiteene",
    "nibio - norsk institutt for bioøkonomi": "NIBIO", "helfo": "Helfo", "økokrim": "Økokrim", "nokut": "NOKUT",
}
# Not a public body with a task under the rules, or a single kommune that wrote a guide.
LEFT_OUT = re.compile(r" kommune$|norce|røde kors|bymisjon|\bdnb\b|\bks\b|^et annet|debio|hjelpefond|^fond |reisegaranti|pensjonskasse$|garantikassen|universitet|høgskole|høgskule|\bntnu\b"
                      r"|kunnskapssenter|^departementet$|^kongen$", re.I)
KEPT = {"statens pensjonskasse"}
# Where Skatteetaten itself explains the forms of the business tax return: the register's own address is only a front page.
TAX_FORMS = "https://www.skatteetaten.no/bedrift-og-organisasjon/skatt/skattemelding-naringsdrivende/"
OWN_PAGES = {"RF-1545": TAX_FORMS + "enk/", "RF-1546": TAX_FORMS + "selskap/", "RF-1547": TAX_FORMS + "innhold-og-struktur-i-skattemeldingen/",
             "RF-1548": TAX_FORMS + "selskap/selskap-med-deltakerfastsetting-sdf/"}
PARTS = "auktvs"  # responsible ministry, does the work, decides complaints, supervises, guides, owns the form

# Who a service is for, by the words in its own line "Hvem er den for". It may be for several groups; one that names none is left without.
GROUPS = [(name, re.compile(words, re.I)) for name, words in (
    ("Barn og unge", r"\bbarn|\bunge|ungdom|\belev|foster|nyfødt|barnehage"),
    ("Familier", r"famili|foreldre|forsørger|ektepar|foresatte|forelder|gravid|fødsel|omsorg for barn|\bmor\b|\bfar\b|adop"),
    ("Studenter og lærlinger", r"student|studer|lærling|høyere utdanning|vitnemål"),
    ("Eldre", r"\beldre|pensjonist|alderspensj|demens|over 6\d år|over 7\d|hjemmeboende"),
    ("Syke og folk med funksjonsnedsettelse", r"\bsyk|pasient|funksjons|skade|diagnose|uføre|psykisk|rus|helse|pårørende|bistand|rehabilit|koordinert|personlig assistanse|hørsel|synshem|syns"),
    ("Arbeidstakere og arbeidssøkere", r"arbeidstak|arbeidssøk|\bansatt|jobb|arbeidsled|yrkes"),
    ("Bedrifter og næringsdrivende", r"bedrift|næring|virksomhet|foretak|arbeidsgiver|butikk|serverings|bønder|\bbonde|gårdbruk|landbruk|fisker|\beiere? av .*(?:skip|fartøy)|selskap|aktør|entrepren"
                                     r"|utbygg|produsent|drosje"),
    ("Boligeiere og byggherrer", r"bolig|\bhus\b|eiendom|tiltakshav|bygg|grunneier|nabo|hytte|tomt|leietak|leier"),
    ("Innvandrere og flyktninger", r"innvandr|flyktning|asyl|utlen|oppholds|statsborgerskap|introduksjonsprogram|norskopplæring"),
    ("Lag og foreninger", r"\blag\b|forening|frivillig|organisasjon|arrangør|kunstner|kultur|idrett"),
    ("Økonomisk vanskeligstilte", r"lav inntekt|gjeld|økonomisk|sosialhjelp|vanskelig(?:e|stil)|uten bolig|råd til"),
    ("Alle innbyggere", r"^alle\b|husholdning|innbygger|publikum"),
    ("Etterlatte", r"etterlat|arving|dødsfall|avdød|død"),
)]

# The body that decides a complaint, by how the text of the appeal rule begins or what it holds. The first that fits is used.
COMPLAINTS = (
    (r"utdanningsdirektoratet\. i noen saker", "Utdanningsdirektoratet"),
    (r"^et overordnet organ, eller det organet arbeids-", "Organ i Nav"),
    (r"nasjonalt klageorgan for helsetjenesten", "Nasjonalt klageorgan for helsetjenesten"),
    (r"^kommunestyret eller fylkestinget", "Klagenemnd i kommunen eller fylket"),
    (r"^kommunestyret|^en klagenemnd som kommunestyret|^kommunens klageorgan", "Kommunens egen klagenemnd"),
    (r"^fylkestinget", "Klagenemnd i fylket"),
    (r"^statsforvalteren|som statsforvalteren har oppnevnt", "Statsforvalteren"),
    (r"^lånekassens", "Lånekassens klagenemnd"),
    (r"^barneverns-", "Barneverns- og helsenemnda"),
    (r"^riksvalgstyret", "Riksvalgstyret"),
    (r"^kommunen", "Kommunen selv"),
    (r"^kystverket", "Kystverket"),
    (r"^datatilsynet", "Datatilsynet"),
)


def form_ministries(source: Source) -> dict[str, list[Any]]:
    """``{owner as the page names it: [the ministry's place in the pyramid's list, the body's page in Enhetsregisteret]}`` (issue #1562).

    The build ties a form to the ministry Enhetsregisteret has above its owner (``steps/forms.py``). An owner whose forms have no ministry,
    or whose ministry is not one of the pyramid's, is left out: the page then gives its forms none. An owner with forms under two ministries is left out too."""
    from .lists import _from_capitals   # the owner's name as the page shows it, so that the two cannot part

    ministries, found, torn = source.pyramid["ministries"], {}, set()
    for f in source.read("forms.json"):
        owner = _from_capitals(f["owner_name"])
        said = f.get("ministry_source") or {}
        said = json.loads(said) if isinstance(said, str) else said   # a json column: the export writes it as the database keeps it, as text
        tie = [ministries.index(f["ministry"]), said.get("url")] if f.get("ministry") in ministries else None
        if owner in found and found[owner] != tie:
            torn.add(owner)
        found.setdefault(owner, tie)
    return {o: t for o, t in sorted(found.items()) if t and o not in torn}


def complaint_body(text: str) -> tuple[str, bool]:
    """The body, and whether the text says that the task may have been given to another."""
    low = text.strip().lower()
    body = next((name for words, name in COMPLAINTS if re.search(words, low)), "Et annet organ")
    return body, "gitt oppgaven videre" in low or body == "Utdanningsdirektoratet"


def _passage(p: dict[str, Any]) -> list[Any]:
    source = p["source"] if isinstance(p.get("source"), dict) else {}
    title = p.get("document_short_title") or p.get("document_title") or ": ".join(x for x in (source.get("publisher"), source.get("title")) if x) or "Kilden"
    return [key(p["document_id"]) if p.get("document_id") else None, p.get("section_number"), p.get("section_title"), tail(p.get("section_id")), title.split(" – ")[0],
            p.get("url") or source.get("url"), p.get("quote")]


def _complaints(appeal: dict[str, Any]) -> tuple[list[list[Any]], list[str], int]:
    rows: dict[str, list[Any]] = {}
    for rule in appeal.get("rules", []):
        body = rule["body"] or {}
        if not body.get("text"):
            continue
        passages = [_passage(p) for p in body["passages"]]
        if body["text"] in rows:
            held = rows[body["text"]][3]
            held += [p for p in passages if p[:4] not in [q[:4] for q in held]]
        else:
            name, given_on = complaint_body(body["text"])
            rows[body["text"]] = [[name], int(given_on), body["text"], passages, body["state"]]
    return list(rows.values()), list(dict.fromkeys(name for row in rows.values() for name in row[0])), int(any(rule["no_appeal"] for rule in appeal.get("rules", [])))


def service_roles(source: Source, documents: Documents, laws: dict[str, list[str]]) -> dict[str, dict[str, Any]]:
    """For each service: the ministries, who does it, who decides complaints and who supervises. ``laws`` has the documents each service rests on."""
    appeals, out = source.read("service_appeals.json"), {}
    for service in source.service_types:
        level, state = service["level"], service.get("state")
        ministries: dict[str, list[str]] = {}
        for k in laws[service["id"]]:
            for ministry in documents.ministries.get(k) or []:
                ministries.setdefault(ministry, []).append(k)
        does = [state["body"]] if state else {"kommune": ["Kommunen"], "fylkeskommune": ["Fylkeskommunen"]}.get(level, ["Kommunen", "Fylkeskommunen"])
        complaints, bodies, none = _complaints(appeals.get(service["id"]) or {})
        supervision, supervisors = [], []
        for k in laws[service["id"]]:
            for named, number, section, quote, over_kommuner in documents.supervisors.get(k, []):
                if over_kommuner and level == "stat":
                    continue
                named = [documents.ministries[k][0] if name == "Departementet" and documents.ministries.get(k) else name for name in named]
                supervision.append([named, k, number, section, documents.short[k], quote])
                supervisors += [name for name in named if name not in supervisors and not (name == "Kommunen" and level != "stat")]
        out[service["id"]] = {"a": [[name, ks] for name, ks in ministries.items()], "u": does, "o": state["ministry"] if state else None,
                              "os": ((state or {}).get("ministry_source") or {}).get("url"), "k": complaints, "kn": bodies, "no": none, "t": supervision[:10], "tn": supervisors[:4]}
    return out


class _Bodies:
    def __init__(self) -> None:
        self.names: dict[str, str] = {}
        self.numbers: dict[str, int] = {}

    def name(self, written: str) -> str | None:
        written = written.strip()
        low = written.lower()
        if low in SAME:
            return SAME[low]
        if LEFT_OUT.search(written) and low not in KEPT:
            return None
        if written.isupper():  # the forms' register writes in capitals
            written = low[:1].upper() + low[1:]
            written = re.sub(r"\b(sf|as)$", lambda m: m[0].upper(), written).replace(" for svalbard", " for Svalbard")
        return self.names.setdefault(low, written)

    def several(self, written: str) -> list[str | None]:
        written = re.sub(r"Barne-, ungdoms(?:,|-) og familiedirektoratet", "Bufdir", written)
        return [self.name(part) for part in re.split(r", (?=[A-ZÆØÅ])| og (?=Bufdir)", written)]

    def put(self, where: dict[int, str], name: str | None, part: str) -> None:
        if name:
            number = self.numbers.setdefault(name, len(self.numbers))
            where[number] = "".join(sorted(set(where.get(number, "") + part), key=PARTS.index))


def _sort_of(name: str) -> int:
    """1 a ministry, 2 a part of a kommune or a county, 0 another."""
    return 1 if name.endswith("departementet") or name == "Statsministerens kontor" else 2 if re.match(r"Kommunen|Fylkeskommunen|Klagenemnd i", name) else 0


def _link_answers(source: Source) -> Iterator[list[dict[str, Any]]]:
    """What the outside links answered, in the parts the export writes (issue #1056). None when the build has no link check."""
    if source.has("link_status.json"):
        yield from (source.read(part["file"].removeprefix("data/")) for part in source.read("link_status.json")["parts"])


def _form_links(source: Source, forms: list[dict[str, Any]]) -> dict[str, str]:
    """The addresses a reader should not be sent to as if they were the form: ``h`` goes to an office's front page, ``d`` is gone."""
    answers = {row["url"]: row for part in _link_answers(source) for row in part}
    path = lambda url: urlparse(url or "").path.strip("/").lower()  # noqa: E731
    out = {}
    for url in sorted({form["web_address"] for form in forms if form["web_address"]}):
        answer = answers.get(url) or {}
        if not path(url) or answer.get("verdict") == "moved_home" or path(answer.get("final_url") or url) in ("person", "no", "en", "nb", "forside"):
            out[url] = "h"
        elif answer.get("verdict") == "dead":
            out[url] = "d"
    return out


def _eu_acts_in_each(source: Source) -> dict[int, int]:
    ids, out = [row[0] for row in source.read("documents.json")], Counter()
    for rows in source.read("eu_acts.json").values():
        out.update({source.rules[ids[row[0]]] for row in rows if ids[row[0]] in source.rules})
    return dict(sorted(out.items()))


def org(source: Source, documents: Documents, roles: dict[str, dict[str, Any]], groups: dict[str, Any]) -> dict[str, Any]:
    """``groups`` is the pack's ``kostra_groups``, or empty: ``kg`` and ``kn`` are then empty and ``kv``, which version of the groups it is, is null, and no kommune is set beside its like by SSB's group."""
    bodies, of_document, of_service = _Bodies(), defaultdict(dict), [{} for _ in source.service_types]
    ministries = source.pyramid["ministries"]
    for row in source.read("documents.json"):
        for ministry in (row[12] or []) if row[0] in source.rules else []:
            bodies.put(of_document[source.rules[row[0]]], bodies.name(ministry), "a")
    forms = source.read("forms.json")
    owner = {form["id"]: form["owner_name"] for form in forms}
    for i, node in enumerate(source.nodes):
        if KINDS[node["t"]] == GUIDANCE:
            for name in bodies.several(node["issuer"]):
                bodies.put(of_document[i], name, "v")
        elif KINDS[node["t"]] == FORM and node["id"] in owner:
            bodies.put(of_document[i], bodies.name(owner[node["id"]]), "s")
    for document_id, i in source.rules.items():
        for named, *_ in documents.supervisors.get(key(document_id), [])[:6]:
            for name in named:
                first = (source.nodes[i]["m"] or [None])[0]
                bodies.put(of_document[i], bodies.name(ministries[first] if name == "Departementet" and first is not None else name), "t")
    for i, service in enumerate(source.service_types):
        role = roles[service["id"]]
        for part, names in (("a", [name for name, _ in role["a"]]), ("u", role["u"]), ("k", role["kn"]), ("t", role["tn"])):
            for name in names:
                bodies.put(of_service[i], bodies.name(name), part)
    count = Counter(number for where in [*of_document.values(), *of_service] for number in where)
    names = list(bodies.numbers)
    return {"o": [[name, _sort_of(name), count[i]] for i, name in enumerate(names)], "d": {i: [[a, b] for a, b in where.items()] for i, where in sorted(of_document.items())},
            "s": [[[a, b] for a, b in where.items()] for where in of_service],
            "al": {name.lower(): bodies.numbers[bodies.name(name)] for name in sorted({n for n in owner.values() if n}) if bodies.name(name) in bodies.numbers},
            "an": [name for name, _ in GROUPS], "a": [[i for i, (_, words) in enumerate(GROUPS) if words.search(service["recipients"] or "")] for service in source.service_types],
            "eu": _eu_acts_in_each(source), "ef": eu_flow(source), "kg": groups.get("of", {}), "kn": groups.get("names", {}), "kv": groups.get("version"), "wl": _form_links(source, forms), "wo": OWN_PAGES}
