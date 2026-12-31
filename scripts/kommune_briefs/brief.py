#!/usr/bin/env python3
"""Write, check and hand in the AI summaries of the kommuner (issue #635). How to do it: docs/notes/2026-12-25-kommune-summaries-by-an-agent.md.

    python scripts/kommune_briefs/brief.py batches                 the batches, and which kommuner in each are still to be done
    python scripts/kommune_briefs/brief.py sheet CODE              what may be named for this kommune: figures, national facts, the state's grant, ROBEK, links
    python scripts/kommune_briefs/brief.py fetch CODE ADDRESS      read one public page, PDF or Framsikt plan as text into the work folder (--js: a page drawn by a script)
    python scripts/kommune_briefs/brief.py fetch-draft CODE        read again every source of its own that the draft rests on
    python scripts/kommune_briefs/brief.py check CODE [CODE …]     the faults a program can see
    python scripts/kommune_briefs/brief.py show CODE               for the second reader: every sentence with its facts, every fact with its quotes and the words around them
    python scripts/kommune_briefs/brief.py changed CODE            for the third reader: only the sentences changed since the second reader saw them
    python scripts/kommune_briefs/brief.py add CODE [CODE …]       put the finished ones in core/publish/drafts/model_drafts.jsonl and take their drafts away

The draft is ``scripts/kommune_briefs/drafts/CODE.json``. Everything fetched goes to the work folder (OGL_WORK, or
``kommune-briefs`` in the system's folder for temporary files) and is never committed. SSB's figures are read from the build that is
live now, so the fingerprint of a summary is the build's own. The rules for a summary are the build's (``ogl_publish.kommunebrief``);
this program adds the ones that only an author needs.
"""
from __future__ import annotations

import hashlib
import html
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile
from collections.abc import Iterator, Mapping
from datetime import date
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "core" / "publish"), str(ROOT / "core" / "ontology"), str(HERE)]

import asking  # noqa: E402
import framsikt  # noqa: E402
from ogl_publish.decisionsheet import LONGEST_PASSAGE, PASSAGES, SHORTEST_PASSAGE, are_passages  # noqa: E402
from ogl_publish.kommunebrief import Figures, check, fact_ids, fingerprint, proof_faults  # noqa: E402

SITE = os.environ.get("OGL_SITE", "https://forvaltningstvilling.no")
WORK = Path(os.environ.get("OGL_WORK") or Path(tempfile.gettempdir()) / "kommune-briefs")
DRAFTS, LINES = HERE / "drafts", ROOT / "core" / "publish" / "drafts" / "model_drafts.jsonl"
PARTS = ("headline", "summary", "changes", "patterns", "decisions", "unsure")
RESTS = {"council": "the kommunestyre's own decision on the budget for 2027", "proposal": "a proposal or a recommendation for 2027", "older": "an older plan", "none": "no budget could be read"}
WORDS = (330, 850)

# SSB's KOSTRA figures that are told in words: name -> (table, SSB's code, what it is).
KOSTRA = {
    "rens": ("11789", "KOSAVLOPtilknopp0000", "Andelen innbyggere på anlegg der rensekravet er oppfylt"),
    "ikkerens": ("11789", "KOSAVLOPtilknikk0003", "Andelen innbyggere på anlegg der rensekravet ikke er oppfylt"),
    "gebyr": ("11789", "KOSaarsgebyravlo0000", "Årsgebyr for avløp uten mva."),
    "ror": ("11789", "KOSAVLOPFornysis0000", "Andelen av avløpsnettet som fornyes per år"),
    "lekk": ("11791", "KOSVREGLekkVann0000", "Andelen vann som lekker ut fra ledningene"),
    "vannror": ("11791", "KOSVREGfornyetle0001", "Andelen av vannledningene som fornyes per år"),
    "vanngebyr": ("11791", "KOSaarsgebyrvann0000", "Årsgebyr for vann uten mva."),
    "inst": ("12209", "KOSsykhjand80aar0000", "Andelen på 80 år og eldre på institusjon"),
    "hjemme": ("12209", "KOShjtj80aarover0001", "Andelen på 80 år og eldre som bruker hjemmetjenester"),
    "under67": ("12209", "KOShjtj066aarand0000", "Andelen brukere av hjemmetjenester som er under 67 år"),
    "dogn": ("12209", "KOSBDU253261oppd0000", "Utgifter per oppholdsdøgn i institusjon"),
    "fag": ("12209", "KOSandelmhelseut0000", "Andelen årsverk i omsorgstjenesten med helsefaglig utdanning"),
    "dagtilbud": ("12209", "KOSandeldagakt670000", "Andelen fra 67 til 79 år med dagaktivitetstilbud"),
    "omsorgandel": ("12209", "KOSANDELNDUPLOM0000", "Omsorgstjenestenes andel av kommunens netto driftsutgifter"),
    "plantid": ("14304", "KOSplanbehandkom0000", "Tiden kommunen bruker fra komplett planforslag til vedtak"),
    "byggtid12": ("14304", "KOSgjsnsakbehtid0000", "Tiden kommunen bruker på byggesøknader med lang frist"),
    "byggtid3": ("14304", "KOSgjsnsakbehtid0001", "Tiden kommunen bruker på byggesøknader med kort frist"),
}
TABLES = {"11789": "Nøkkeltall for kommunalt avløp", "11791": "Nøkkeltall for kommunalt drikkevann", "12209": "Nøkkeltall for helse og omsorg",
          "14304": "Nøkkeltall for plan- og byggesaksbehandling"}
YEARS = ("2024", "2025")


def load(path: Path) -> Any:
    return json.loads(path.read_text("utf-8"))


def listed() -> dict[str, Any]:
    return load(HERE / "kommuner.json")


def draft_of(code: str) -> dict[str, Any]:
    return load(DRAFTS / f"{code}.json")


# --- what the figures and the national facts are ---------------------------------------------------------------------------------

def kept(name: str, address: str) -> Any:
    """A file of data, asked for once a day and kept in the work folder."""
    path = WORK / "data" / f"{date.today().isoformat()}-{name}.json"
    if not path.exists():
        with urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": asking.AGENT}), timeout=90) as answer:
            body = answer.read()
        json.loads(body)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    return load(path)


def as_built(value: Any) -> Any:
    """The build holds a whole number as 7, and the exported file may write 7.0. The fingerprint is made of the build's."""
    return int(value) if isinstance(value, float) and value.is_integer() else value


def live(code: str) -> dict[str, Any]:
    return kept(f"kommune-{code}", f"{SITE}/data/kommune/{code}.json")


def figures_for(codes: list[str]) -> Figures:
    """The figures of the live build, in the shape the build's own gate reads them."""
    areas, ahead = kept("service_areas", f"{SITE}/data/service_areas.json"), kept("service_area_forecasts", f"{SITE}/data/service_area_forecasts.json")
    wanted = set(codes)
    whole = {c: live(c) for c in codes}
    return Figures(
        [{**r, "region_code": c} for c, w in whole.items() for r in w["population"]],
        [{**r, "region_code": c, "value": as_built(r["value"]), "country": as_built(r["country"])} for c, w in whole.items() for r in w["key_figures"]],
        [{**r, "cost_id": line} for line, rows in areas["kommuner"].items() for r in rows],
        [{"cost_id": line, "region_code": c, "alternative": a, "year": y, "residents": n, "net_at_unchanged_cost_per_resident": net, "net_change": change}
         for line, by in ahead.items() for c, rows in by.items() if c in wanted for a, y, n, net, change in rows],
        [line for area in areas["areas"] for line in area["cost_lines"]])


def _kostra(table: str) -> dict[tuple[str, str, str], float | None]:
    codes = ",".join(c for t, c, _ in KOSTRA.values() if t == table)
    d = kept(f"ssb-{table}", f"https://data.ssb.no/api/pxwebapi/v2/tables/{table}/data?lang=no&outputFormat=json-stat2&valueCodes[KOKkommuneregion0000]=*&valueCodes[ContentsCode]={codes}&valueCodes[Tid]={','.join(YEARS)}"
             .replace("[", "%5B").replace("]", "%5D"))
    where = [d["dimension"][k]["category"]["index"] for k in d["id"]]
    size, out = d["size"], {}
    names = {"KOKkommuneregion0000": 0, "ContentsCode": 1, "Tid": 2}
    order = [names[k] for k in d["id"]]
    for a, i in where[0].items():
        for b, j in where[1].items():
            for c, k in where[2].items():
                key = [""] * 3
                for place, code in zip(order, (a, b, c), strict=True):
                    key[place] = code
                value = d["value"][(i * size[1] + j) * size[2] + k]
                out[(key[0], key[1], key[2])] = None if value is None else round(value, 1)
    return out


TWO_NAMES = ("5041", "5043", "5518", "5540", "5610", "5612", "5628", "5636")   # the report has their Sami name first


def _find(name: str, statement: str, code: str, kommune: str) -> list[dict[str, Any]]:
    """Where the words behind a fact for this kommune stand, for the build to look up (``ogl_publish.factwords``, issue #669)."""
    if name == "tf":
        return [{"words": ["Lista inneholder kommunenummer"], "rows": [code if code in TWO_NAMES else f"{code} {kommune.split(' (')[0]}"]}]
    if name == "dsb":
        return [{"answers": [m for m, said in (("dsb-ku-ros-year", "sårbarhetsanalyse"), ("dsb-ku-exercise", "siste øvelse"), ("dsb-ku-outage-exercise", "Har kommunen øvd")) if said in statement]}]
    rates = [{"url": "https://www.skatteetaten.no/satser/arbeidsgiveravgift/", "title": "Skatteetaten, satsene for hver sone", "rows": ["Ordinære næringer", "V | 0"]}] if "uten arbeidsgiveravgift" in statement else []
    return [{"url": "https://datawrapper.dwcdn.net/cpf6k/13/dataset.csv", "title": "Tabellen på Skatteetatens side, som egen fil", "rows": ["Kommunenr.", f"{code} |"], "every": True}, *rates]


def national(code: str, everything: Mapping[str, Any]) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]], dict[str, str]]:
    """The facts any summary may name by id alone, their sources, and the numbers behind them for the writer's eyes only."""
    own, facts, behind = everything["kommuner"][code], {}, {}
    sources = {k: dict(v) for k, v in everything["sources"].items()}
    for table, title in TABLES.items():
        sources[f"ssb-{table}"] = {"publisher": "SSB", "title": f"Tabell {table}: {title}", "url": f"https://www.ssb.no/statbank/table/{table}", "read_on": date.today().isoformat()}
    for name, (table, contents, label) in KOSTRA.items():
        cells = _kostra(table)
        now, before, country = cells.get((code, contents, YEARS[1])), cells.get((code, contents, YEARS[0])), cells.get(("EAK", contents, YEARS[1]))
        if now is None or country is None:
            continue
        said = [f"høyere enn landet i {YEARS[1]}" if now > country else f"lavere enn landet i {YEARS[1]}" if now < country else f"som landet i {YEARS[1]}"]
        if before is not None:
            said.append(f"høyere enn i {YEARS[0]}" if now > before else f"lavere enn i {YEARS[0]}" if now < before else f"det samme som i {YEARS[0]}")
        facts[name] = {"source": f"ssb-{table}", "statement": f"{label}: {', og '.join(said)}." + (" Tallet er null." if now == 0 else ""),
                       "ssb": {"contents": [contents], "regions": [code, "EAK"], "years": list(YEARS)}}
        behind[name] = f"{now} (the country {country}; {YEARS[0]}: {before})"
    for name, statement in own["facts"].items():
        facts[name] = {"source": {"tf": "tf", "sone": "soner", "dsb": "dsb"}[name], "statement": statement, "find": _find(name, statement, code, own["name"])}
    for name, fact in everything["for_all"].items():
        if (name == "esa" and "sone" not in facts) or (name.startswith("sfo") and not own["least_central"]):
            continue
        facts[name] = dict(fact)
    if (live(code).get("robek") or {}).get("listed"):
        r = live(code)["robek"]
        facts["robek"] = {"source": "robek", "statement": f"{own['name']} sto i ROBEK, registeret over kommuner i økonomisk ubalanse, {_day(r['as_of'])}.",
                          "find": [{"words": ["kommuner står på ROBEK-lista per"], "rows": [own["name"]]}]}
        sources["robek"] = {"publisher": r["read_from"], "title": "Kommuner i ROBEK, gjengitt etter departementets register", "url": r["read_from_url"], "read_on": r["read_on"]}
    for r in answers(code):
        facts[r["id"]] = {"source": "dsb", "statement": f"{own['name']} svarte selv i {r['period']} på spørsmålet «{r['asked']}»: {r['text']}.", "find": [{"answers": [r["id"]]}]}
    for r in climate(code):
        facts[r["id"]] = {"source": r["id"], "statement": r["statement"]}
        sources[r["id"]] = {"publisher": r["publisher"], "title": f"Klimaprofil for {own['name']}", "url": r["url"], "read_on": date.today().isoformat()}
        behind[r["id"]] = r["behind"]
    return facts, sources, behind


def answers(code: str) -> list[dict[str, Any]]:
    """What the kommune itself answered DSB about preparedness, as the build has it (#733). A question it did not answer is not here: that is never a no."""
    return [{"id": r["id"], "asked": r["asked"], "period": f["period"], "text": f["text"], "note": r.get("note"), "ties": r.get("ties") or []}
            for r in live(code).get("outlook") or [] if r.get("basis") == "self_reported" and r["publisher"].endswith("(DSB)") for f in r["figures"][:1] if f.get("text")]


HIGH = "Norsk klimaservicesenter har beregnet, for et scenario med høye utslipp, at"
ADVICE = "Norsk klimaservicesenter anbefaler å legge et påslag på dagens tall for"


def _ends(figure: Mapping[str, Any]) -> tuple[float, float]:
    """The lowest and the highest of a figure that may be a span ("6–12 dager per år")."""
    found = [float(n.replace(",", ".")) for n in re.findall(r"\d+(?:,\d+)?", figure["text"])] if figure.get("text") else [float(figure["value"])]
    return found[0], found[-1]


CLIMATE = {   # what each figure says in words; None where the figure points no way worth telling. The figure itself is for the writer, never to be written
    "climate-rain-allowance": lambda f: f"{ADVICE} kraftig regn når overvann planlegges. Rådet er likt i hele landet.",
    "climate-flood-allowance": lambda f: f"{ADVICE} flom i elver og bekker. Hvor stort det skal være, avhenger av elva.",
    "climate-storm-surge-200": lambda f: "Norsk klimaservicesenter oppgir hvilken stormflo vanlige bygg langs kysten i kommunen bør planlegges for.",
    "climate-storm-surge-upper": lambda f: "Norsk klimaservicesenter oppgir hvilken stormflo bygg som er avgjørende for beredskapen, bør planlegges for.",
    "climate-sea-level": lambda f: f"{HIGH} havet i kommunen {'stiger' if f[-1]['value'] > 0 else 'ikke stiger'} fram mot 2100. Usikkerheten er stor." if f[-1].get("value") is not None else None,
    "climate-precipitation": lambda f: f"{HIGH} nedbøren over året {'øker' if f[-1]['value'] > 0 else 'ikke øker'} mot slutten av århundret." if f[-1].get("value") is not None else None,
    "climate-temperature": lambda f: f"{HIGH} det blir varmere mot slutten av århundret." if (f[-1].get("value") or 0) > 0 else None,
    "climate-heavy-rain-days": lambda f: f"{HIGH} det blir flere døgn med kraftig nedbør mot slutten av århundret."
    if len(f) == 2 and all(after > before for before, after in zip(_ends(f[0]), _ends(f[1]))) else None,
    "climate-landslide": lambda f: f"Norsk klimaservicesenter vurderer skred i et endret klima slik: «{f[-1]['text']}»" if f[-1].get("text") else None,
    "climate-drought": lambda f: f"Norsk klimaservicesenter skriver om sommeren, for et scenario med høye utslipp: «{f[-1]['text']}»" if f[-1].get("text") else None,
    "climate-snow-season": lambda f: f"{HIGH} skisesongen blir kortere mot slutten av århundret." if (f[-1].get("text") or "").endswith(("måned", "måneder")) else None,
}


def climate(code: str) -> list[dict[str, Any]]:
    """What Norsk klimaservicesenter has computed for the kommune (#636), told in words. ``behind`` has the figures."""
    out = []
    for r in live(code).get("outlook") or []:
        figures = sorted((f for f in r["figures"] if f.get("text") or f.get("value") is not None), key=lambda f: f["period"])
        if r["id"] in CLIMATE and figures and (statement := CLIMATE[r["id"]](figures)):
            unit = f" {r['unit']}" if r.get("unit") else ""
            behind = "; ".join(f"{f['period']}: {f['text'] or str(f['value']) + unit}" for f in figures)
            out.append({"id": r["id"], "statement": statement, "publisher": r["publisher"], "url": figures[-1].get("url") or r["page"], "behind": behind, "note": r.get("note")})
    return out


def _day(iso: str) -> str:
    months = "januar februar mars april mai juni juli august september oktober november desember".split()
    year, month, day = iso.split("-")
    return f"{int(day)}. {months[int(month) - 1]} {year}"


# --- the kommune's own sources, as text in the work folder -----------------------------------------------------------------------

def folder(code: str) -> Path:
    return WORK / "src" / code


def address(url: str) -> str:
    return urllib.parse.unquote(url).rstrip("/")


def pages(code: str) -> dict[str, list[str]]:
    """The fetched texts by address."""
    out: dict[str, list[str]] = {}
    for path in sorted(folder(code).rglob("*.txt")):
        text = path.read_text("utf-8")
        if path.name != "INDEX.txt" and (m := re.search(r"^ADRESSE: (\S+)", text, re.MULTILINE)):
            out.setdefault(address(m[1]), []).append(text)
    return out


_SAME = str.maketrans({"“": '"', "”": '"', "«": '"', "»": '"', "’": "'", "‘": "'", "–": "-", "−": "-", "|": None, "\u00ad": None})


def _even(text: str) -> str:
    return re.sub(r"\s+", "", text.translate(_SAME)).lower()


def find(quote: str, texts: list[str]) -> tuple[str, str] | None:
    """The quote as the source writes it, and the words around it, or None. Only spaces, dashes, quotation marks and capitals may differ."""
    wanted = _even(quote)
    for text in texts:
        at, letters = [], []
        for i, ch in enumerate(text):
            for x in _even(ch):
                letters.append(x)
                at.append(i)
        start = "".join(letters).find(wanted)
        if wanted and start >= 0:
            first, last = at[start], at[start + len(wanted) - 1] + 1

            def clean(part: str) -> str:   # the page has a space where Framsikt's table has a cell or a link
                return " ".join(part.replace("\u00ad", "").replace("|", " ").replace("Lenke åpnes", " Lenke åpnes").split())
            return clean(text[first:last]), f"…{clean(text[max(0, first - 350):first])} [[ {clean(text[first:last])} ]] {clean(text[last:last + 350])}…"
    return None


def fetch(code: str, url: str, drawn: bool = False) -> str:
    """One public address read as text. robots.txt is asked first and obeyed, and a site that refuses programs is left alone."""
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname or ""
    if why := asking.refusal(url):
        return f"NOT READ: {why}"
    out = folder(code)
    out.mkdir(parents=True, exist_ok=True)
    if "framsikt.net" in host and re.search(r"/(bm|ps|mr)-", url):
        base = url.split("#")[0].rstrip("/")
        name = re.sub(r"\W+", "-", base.split("/")[-1])[:40]
        chapters = framsikt.dump(base, out / name)
        if chapters:
            return f"{chapters} chapters in {out / name} (see INDEX.txt)"
        if not (drawn and "/polsim/" in url):   # a party's own budget there has no chapters, only a page drawn by a script
            return "NOT READ: no chapters there. A guessed Framsikt address answers also when it is wrong. Is the address a party's own budget (/polsim/)? Try --js."
    time.sleep(1)
    try:
        body = asking.get(url)   # also before a browser draws the page: a redirect to a closed site ends here
    except OSError as error:
        return f"NOT READ: {error}"
    columns = ""
    if drawn:
        text = subprocess.run(["node", "-e", "const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();const p=await b.newPage({userAgent:process.argv[2]});const r=await p.goto(process.argv[1],"
                               "{timeout:40000});if(r&&!r.ok()){console.error('HTTP '+r.status());process.exit(1)}await p.waitForTimeout(4000);console.log(await p.innerText('body'));await b.close()})()", url, asking.AGENT],
                              capture_output=True, text=True, check=False).stdout
        if not text.strip():
            return "NOT READ: the page gave no text"
    else:
        if body[:5] == b"%PDF-":
            text, columns = (subprocess.run(["pdftotext", *how, "-", "-"], input=body, capture_output=True, check=False).stdout.decode("utf-8", "replace") for how in (["-layout"], []))
        elif body[:2] == b"PK":
            packed = zipfile.ZipFile(io.BytesIO(body))
            text = html.unescape("\n".join(re.sub(r"<[^>]+>", "", re.sub(r"</(w|a):p>", "\n", packed.read(n).decode("utf-8", "replace")))
                                           for n in packed.namelist() if re.search(r"word/document.xml|slides/slide\d+.xml", n)))
        else:
            page = body.decode("utf-8", "replace")
            links = [(framsikt.plain(a).replace("\n", " ")[:90], urllib.parse.urljoin(url, html.unescape(u))) for u, a in re.findall(r'<a\b[^>]*?href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', page, re.DOTALL)]
            text = framsikt.plain(page) + "\n\nLENKER PÅ SIDEN\n" + "\n".join(
                f"{a} -> {u}" for a, u in links if u.startswith("http") and re.search(r"budsjett|økonomi|okonomi|plan|vedtak|omstilling|skole|sjukeheim|sykehjem|omsorg|barnehage|framsikt|pdf|nyhe|aktuel", a + u, re.IGNORECASE))[:12000]
    name = re.sub(r"[^a-z0-9]+", "-", urllib.parse.unquote((parts.path + parts.query).lower().rstrip("/").split("/")[-1]) or "forside")[:60]
    path = out / f"{name}-{hashlib.sha256(url.encode()).hexdigest()[:6]}.txt"
    path.write_text(f"ADRESSE: {url}\n\n{text}\n", "utf-8")
    if columns:   # tables need the page as it lies, and a page set in columns needs one column at a time: a quote may stand in either
        path.with_name(path.stem + "-spalter.txt").write_text(f"ADRESSE: {url}\n\n{columns}\n", "utf-8")
    return f"{path}  {len(text)} letters" + ("  (very little text: a scanned PDF, or a page drawn by a script: try --js)" if len(text) < 1500 else "")


# --- the check -------------------------------------------------------------------------------------------------------------------

_BAD = re.compile(r"datagrunnlag|lest ut av|lest inn|KI-økt|prosjektets|\bslag\b|robust|helhetlige? (?!risiko)|bærekraftig|kandidat|proaktiv|synergi|optimaliser|verdiskap|tjenesteportefølj|innsatsfaktor|demografi"
                  r"|brutto driftsinntekt|gearing|i tråd med|adresser\w* (?:utfordr|behov)|—| – |→", re.IGNORECASE)
_AHEAD = re.compile(r"\{(pop|per80|diff|sum|omsorg|skole):[^}]*20[345]0")
_WHOSE = re.compile(r"SSB|vente|framskriv")
_WILL = re.compile(r"\b(blir|vil|kommer til å|dobles|faller|vokser)\b")
# Words that have made a sentence go further than its source. They are not wrong in themselves: the reader looks at each.
_LOOK = re.compile(r"\b(bare|alle|aldri|alltid|ingen|uansett|garantert|først nå|begynner|igjen|for første gang|mest|størst|eneste|derfor|fordi|dermed|snart|raskt|dobl\w+|dobbelt)\b", re.IGNORECASE)
_GRANT = re.compile(r"rammetilskudd|frie inntekt|statstilskudd|penge\w* fra staten|tilskudd\w* fra staten", re.IGNORECASE)


def sentences(draft: Mapping[str, Any]) -> Iterator[tuple[str, str, str, list[str]]]:
    """(where, kind, sentence, facts) for all a reader meets, one sentence at a time, titles and the parts of an option too."""
    def split(where: str, kind: str, text: str, facts: list[str]) -> Iterator[tuple[str, str, str, list[str]]]:
        for s in re.split(r"(?<=[.?!])\s+(?=[A-ZÆØÅ«])", text):
            yield where, kind, s, facts

    def said(where: str, s: Mapping[str, Any]) -> Iterator[tuple[str, str, str, list[str]]]:
        yield from split(where, s["kind"], s["text"], s["facts"])

    yield from said("headline", draft["headline"])
    for i, s in enumerate(draft["summary"], 1):
        yield from said(f"summary {i}", s)
    for i, c in enumerate(draft["changes"], 1):
        yield f"change {i} title", "fakta", f"{c['title']} ({c['when']}, {c['status']})", c["fact"]["facts"]
        yield from said(f"change {i} fact", c["fact"])
        yield from said(f"change {i} here", c["here"])
    for i, p in enumerate(draft["patterns"], 1):
        yield f"pattern {i} title", p["kind"], p["title"], p["facts"]
        yield from said(f"pattern {i}", p)
    for i, d in enumerate(draft["decisions"], 1):
        yield f"decision {i} title", "forslag", f"{d['title']} ({d['when']})", d["why"]["facts"]
        yield from said(f"decision {i} why", d["why"])
        for j, o in enumerate(d["options"], 1):
            yield f"decision {i} option {j} title", "forslag", f"{o['field']}: {o['title']}", o["facts"]
            yield from split(f"decision {i} option {j} gives", "forslag", o["gives"], o["facts"])
            yield from split(f"decision {i} option {j} costs", "forslag", o["costs"], o["facts"])
    for i, t in enumerate(draft["unsure"], 1):
        yield from split(f"unsure {i}", "unsure", t, [])


def line_of(draft: Mapping[str, Any], code: str, figures: Figures, everything: Mapping[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """The line for model_drafts.jsonl, and what is wrong with the draft before the build's own gate has seen it."""
    faults: list[str] = []
    given, sources, _ = national(code, everything)
    own, own_sources = draft.get("own_facts", {}), draft.get("own_sources", {})
    if extra := set(draft) - {*PARTS, "own_facts", "own_sources", "rests_on", "council_unread", "state", "written_on", "generated_by"}:
        faults.append(f"fields that are not known: {sorted(extra)}")
    line: dict[str, Any] = {"id": f"kommune_brief-{code}", "kind": "kommune_brief", "region_code": code, "written_on": draft.get("written_on") or date.today().isoformat(),
                            "generated_by": draft.get("generated_by", everything["generated_by"]), "review_status": "unreviewed", **{k: draft[k] for k in PARTS}, "facts": {}, "sources": {}, "figures_sha256": ""}
    if draft.get("council_unread") is not None:
        line["council_unread"] = draft["council_unread"]   # the page says it in a box beside the text (#739)
    texts, ids = pages(code), fact_ids(line)
    for name in ids:
        if name in own:
            fact = own[name]
            source = own_sources.get(fact["source"])
            if not source or set(source) - {"read_on"} != {"publisher", "title", "url"}:
                faults.append(f"{name}: its source needs publisher, title and url, and may have read_on")
                continue
            passages = []
            if address(source["url"]) not in texts:
                faults.append(f"{name}: {source['url']} is not in the work folder. Run fetch or fetch-draft; if the site refuses, the fact goes out")
            for quote in fact.get("quotes") or []:
                found = find(quote, texts.get(address(source["url"]), []))
                if not found and address(source["url"]) in texts:
                    faults.append(f"{name}: QUOTE NOT FOUND at {source['url']}: {quote[:90]}")
                passages.append(re.sub(r"\s*\|\s*", " ", found[0]).strip() if found else " ".join(quote.split()))
            if not passages or not are_passages(passages):
                faults.append(f"{name}: needs 1 to {PASSAGES} quotes, each {SHORTEST_PASSAGE} to {LONGEST_PASSAGE} letters and not shortened; now {[len(p) for p in passages]}")
            line["facts"][name] = {"source": fact["source"], "statement": fact["statement"], "passages": passages}
            line["sources"][fact["source"]] = {**{k: source[k] for k in ("publisher", "title", "url")}, "read_on": source.get("read_on") or date.today().isoformat()}
        elif name in given:
            line["facts"][name] = given[name]
            line["sources"][given[name]["source"]] = sources[given[name]["source"]]
        elif ":" not in name:
            faults.append(f"{name}: neither a figure, a national fact nor one of own_facts")
    if unused := sorted(set(own) - set(ids)):
        faults.append(f"own facts that no sentence rests on: {unused}")
    line["figures_sha256"] = fingerprint({n: f.value for n in ids if n not in line["facts"] and (f := figures.of(n, code))})
    return line, faults


_SAVING = re.compile(r"\b(?:\w*innspar\w*|\w*bespar\w*|spar(?:er|es|te|t|ing|inga|ingen|inger|ingene)\b|spar\b(?! strøm)|spare(?!peng|fond|bank|konto)\w*|sparings\w*)", re.IGNORECASE)   # each word made with «spare», but «sparepenger» and «sparefond» name the reserve, a «sparebank» is a bank, and «spar strøm» is about power


def called_saving(text: str) -> list[str]:
    """The words that call a lower figure a saving, outside the source's own words in «» (AGENTS.md rule 5). A reserve may still be called «sparepenger»."""
    return _SAVING.findall(re.sub(r"«[^»]*»", "«»", text))


def author_faults(draft: Mapping[str, Any], robek: Mapping[str, Any]) -> tuple[list[str], list[str]]:
    """What an author must mend, and what a reader must look at."""
    faults, look = [], []
    words = 0
    said = list(sentences(draft))
    for where, _, text, _ in said:
        words += len(text.split())
        if m := _BAD.search(text):
            faults.append(f"{where}: a word or sign we do not use, «{m[0]}»: {text[:80]}")
        if (_AHEAD.search(text) or (_WILL.search(text) and re.search(r"\b20[3-9]\d\b", re.sub(r"\{[^}]*\}", "", text)))) and not _WHOSE.search(text):
            faults.append(f"{where}: a projection told as fact. Say whose it is («SSB venter»): {text[:110]}")
        if words_used := called_saving(text):
            faults.append(f"{where}: a lower figure is never called a saving, «{words_used[0]}». Say «kutt», «reduksjon» or «lavere ramme»: {text[:110]}")
        if m := _LOOK.search(text):
            look.append(f"{where}: does the source carry «{m[0]}»? {text[:110]}")
        if _GRANT.search(text):
            look.append(f"{where}: money from the state. Does it hold after Stortinget's vote? See sheet: {text[:110]}")
        if "over 80 år" in text and re.search(r"\{(pop:80\+|per80|sum:80\+|diff:80\+)", text):
            look.append(f"{where}: SSB counts those who are 80 as well. Say «80 år og eldre»: {text[:110]}")
        if where.endswith("gives") and not re.search(r"\bkan\b", text, re.IGNORECASE):
            look.append(f"{where}: a possible effect told as certain? {text[:110]}")
    faults += [f"{name}: a lower figure is never called a saving, «{w[0]}»: {f['statement'][:110]}" for name, f in draft["own_facts"].items() if (w := called_saving(f["statement"]))]
    if not any(o["field"] == "Teknologi" for d in draft["decisions"] for o in d["options"]):
        faults.append("no alternative with the field «Teknologi»: one of the decisions must offer a way with technology")
    if not WORDS[0] <= words <= WORDS[1]:
        faults.append(f"{words} words; keep between {WORDS[0]} and {WORDS[1]}")
    if len(draft["headline"]["text"]) > 95:
        faults.append(f"the headline has {len(draft['headline']['text'])} letters, at most 95")
    for part, (least, most) in {"summary": (2, 4), "changes": (2, 5), "patterns": (2, 4), "decisions": (2, 4), "unsure": (1, 4)}.items():
        if not least <= len(draft[part]) <= most:
            faults.append(f"{part}: {least} to {most}")
    if any(not 2 <= len(d["options"]) <= 4 for d in draft["decisions"]):
        faults.append("each decision has 2 to 4 options")
    rests = draft.get("rests_on")
    if rests not in RESTS:
        faults.append(f"rests_on must say what the text rests on: {', '.join(f'{k} ({v})' for k, v in RESTS.items())}")
    elif rests == "council" and draft.get("council_unread") is not None:
        faults.append("council_unread is only for a text that does not rest on the kommunestyre's own decision")
    elif rests != "council" and not isinstance(draft.get("council_unread"), dict):
        faults.append('council_unread is missing: {"read": "what was read in its place, in words", "dated": "2026-11-24" or null}, or read and dated both null when no budget was read')
    elif rests != "council" and (draft["council_unread"].get("read") is None) != (rests == "none"):
        faults.append('council_unread: read is null when, and only when, rests_on is "none"')
    everything = " ".join(t for _, _, t, _ in said)
    if robek.get("listed") and "ROBEK" not in everything:
        faults.append("the kommune is in ROBEK and the text does not say so: name the fact robek")
    if not robek.get("listed") and "ROBEK" in everything:
        look.append(f"the text names ROBEK, and the kommune is not on the list of {robek.get('as_of')}")
    return faults, look


def judge(code: str, figures: Figures, everything: Mapping[str, Any]) -> tuple[dict[str, Any], list[str], list[str]]:
    draft = draft_of(code)
    line, faults = line_of(draft, code, figures, everything)
    more, look = author_faults(draft, live(code).get("robek") or {})
    _, reasons = check(line, figures)
    return line, faults + more + reasons + [r for r in proof_faults(line) if r not in reasons], look


def neighbours_in(draft: Mapping[str, Any]) -> list[str]:
    """Kommuner whose residents the draft adds up ({sum:…}): their figures are needed too."""
    return sorted({c for n in re.findall(r"sum:[^:\"]+:\d{4}:([\d,]+)", json.dumps(draft)) for c in n.split(",")})


# --- the commands ----------------------------------------------------------------------------------------------------------------

def done() -> set[str]:
    return {d["region_code"] for d in map(json.loads, LINES.read_text("utf-8").splitlines()) if d["kind"] == "kommune_brief"}


def batches(everything: Mapping[str, Any]) -> None:
    finished = done()
    for number, codes in enumerate(everything["batches"], 1):
        left = [f"{c} {everything['kommuner'][c]['name']}" + (" (draft)" if (DRAFTS / f"{c}.json").exists() else "") for c in codes if c not in finished]
        print(f"Batch {number}: " + (", ".join(left) if left else "done"))
    print(f"\n{len(finished)} of {len(everything['kommuner'])} kommuner have a summary. Left to another session: {', '.join(everything['left_to_others'])}")


def sheet(code: str, everything: Mapping[str, Any]) -> None:
    own, whole, figures = everything["kommuner"][code], live(code), figures_for([code])
    facts, _, behind = national(code, everything)
    print(f"# {own['name']} ({code}), {own['fylke']}\n\n## SSB's figures of the live build (id: what it says -> how it is written)")
    groups = sorted({r["group_id"].removeprefix("group:age:") for r in whole["population"]})
    names = [f"pop:{g}:{y}" for g in groups for y in ("2026", "2030", "2040")] + [f"diff:{g}:2026:{y}" for g in groups for y in ("2030", "2040")] + [f"per80:{y}" for y in ("2026", "2030", "2040")]
    names += [f"{who}:{k}:{y}" for k in ("net_operating_result", "free_reserve", "net_loan_debt", "net_interest", "uncovered_overspending") for who, ys in (("key", ("2023", "2024", "2025")), ("land", ("2025",))) for y in ys]
    names += [f"{k}:add:{y}" for k in ("omsorg", "skole") for y in ("2030", "2040")]
    for name in names:
        if f := figures.of(name, code):
            print(f"{name}: {f.statement} -> «{f.text}»")
    told = {r["id"]: r for r in answers(code)}
    print("\n## National facts (id: statement ## the numbers behind, for you, never to be written)")
    for name, fact in facts.items():
        if name not in told and name not in CLIMATE:
            print(f"{name}: {fact['statement']}" + (f" ## {behind[name]}" if name in behind else ""))
    if told:
        print("\n## The kommune's own answers to DSB on preparedness (id: statement ## what the rules or DSB say; AI made the tie, unreviewed)\n"
              "Told as what the kommune answered, never as what is so, and never as a breach of a rule. A question that is missing was not answered: that is not a no.")
        for name, r in told.items():
            says = "; ".join(f"{t['document_short_title']} § {t['section_number']}: «{t['quote']}»" if t["kind"] == "law" else f"DSB's advice: «{t['quote']}»" for t in r["ties"] if r["text"] in t["answers"])
            print(f"{name}: {facts[name]['statement']}" + (f" ({r['note']})" if r["note"] else "") + (f" ## {says}" if says else ""))
    if weather := climate(code):
        print("\n## The climate, computed for a scenario with high emissions (id: statement ## the figures, for you, never to be written)\n"
              "Not measured, and not a forecast for a year. The rise of the sea is very uncertain. The allowance for heavy rain is the same in the whole country: it says nothing special about this kommune.")
        for r in weather:
            print(f"{r['id']}: {r['statement']} ## {r['behind']}" + (f" ({r['note']})" if r["note"] else ""))
    if g := whole.get("state_grants"):
        print(f"\n## The state's general grant in 2027 (1 000 kr; for you, never to be written)\nproposed in October {g['proposed']}, after Stortinget's vote {g['rammetilskudd']}, change {g['change']}, "
              f"of it for new tasks and lower tax {g['change'] - g['per_resident'] - g['schools'] - g['correction']}")
    print(f"\n## Where to look\nhttps://{own['host']}")
    for link in own["links"]:
        print("  " + link)
    print("fetched: " + (", ".join(str(p.relative_to(folder(code))) for p in sorted(folder(code).rglob("*.txt"))[:90]) or "nothing yet"))


def show(code: str, everything: Mapping[str, Any]) -> None:
    draft = draft_of(code)
    figures = figures_for(sorted({code, *neighbours_in(draft)}))
    line, faults, look = judge(code, figures, everything)
    seen = WORK / "seen" / f"{code}.json"   # what the second reader saw, for the third
    if not seen.exists():
        seen.parent.mkdir(parents=True, exist_ok=True)
        seen.write_text(json.dumps(draft, ensure_ascii=False), "utf-8")
    said = list(sentences(draft))
    print(f"# {everything['kommuner'][code]['name']} ({code}): {len(said) + len(draft.get('own_facts', {}))} to judge\n")
    for where, kind, text, facts in said:
        filled = re.sub(r"\{([^{}]*)\}", lambda m: f.text if (f := figures.of(m[1], code)) else m[0], text)
        print(f"{where} [{kind}] {filled}" + (f"  <{', '.join(facts)}>" if facts else ""))
    _facts(line, code, figures, set(line["facts"]) | set(fact_ids(line)))
    print("\n## The program's own faults\n" + "\n".join(faults or ["none"]) + "\n\n## Look at these\n" + "\n".join(look or ["none"]))


def _facts(line: Mapping[str, Any], code: str, figures: Figures, names: set[str]) -> None:
    texts = pages(code)
    print("\n## The facts")
    for name in fact_ids(line):
        if name not in names:
            continue
        if fact := line["facts"].get(name):
            source = line["sources"][fact["source"]]
            print(f"\n{name}: {fact['statement']}\n   {source['publisher']}: {source['title']} {source['url']}")
            for passage in fact.get("passages", []):
                found = find(passage, texts.get(address(source["url"]), []))
                print("   " + (found[1] if found else f"NOT FOUND IN THE WORK FOLDER: {passage}"))
        elif f := figures.of(name, code):
            print(f"{name}: {f.statement}")


def changed(code: str, everything: Mapping[str, Any]) -> None:
    seen = WORK / "seen" / f"{code}.json"
    if not seen.exists():
        sys.exit(f"nobody has run show {code} here, so there is nothing to compare with")
    draft, before = draft_of(code), load(seen)
    figures = figures_for(sorted({code, *neighbours_in(draft)}))
    line, _ = line_of(draft, code, figures, everything)
    old = {text for _, _, text, _ in sentences(before)}
    names: set[str] = {n for n, f in draft.get("own_facts", {}).items() if f != before.get("own_facts", {}).get(n)}
    print(f"# {everything['kommuner'][code]['name']} ({code}): what is new since the second reader\n")
    for where, kind, text, facts in sentences(draft):
        if text not in old:
            names |= set(facts)
            told = re.sub(r"\{([^{}]*)\}", lambda m: f.text if (f := figures.of(m[1], code)) else m[0], text)
            print(f"{where} [{kind}] {told}  <{', '.join(facts)}>")
    _facts(line, code, figures, names)


def add(codes: list[str], everything: Mapping[str, Any]) -> int:
    ready = []
    for code in codes:
        draft = draft_of(code)
        line, faults, _ = judge(code, figures_for(sorted({code, *neighbours_in(draft)})), everything)
        if draft.get("state") != "read":
            faults.append('state must be "read": a second reader has judged every sentence, and a third the changed ones')
        if faults:
            print(f"{code}: NOT ADDED\n  " + "\n  ".join(faults))
            continue
        ready.append((code, json.dumps(line, ensure_ascii=False)))
    if len(ready) < len(codes):
        return 1
    lines = [x for x in LINES.read_text("utf-8").splitlines() if x.strip() and json.loads(x).get("id") not in {f"kommune_brief-{c}" for c, _ in ready}]
    last = max(i for i, x in enumerate(lines) if json.loads(x)["kind"] == "kommune_brief")
    lines[last + 1:last + 1] = [x for _, x in ready]
    LINES.write_text("\n".join(lines) + "\n", "utf-8")
    for code, _ in ready:
        (DRAFTS / f"{code}.json").unlink()
        print(f"{code}: added, and its draft is taken away")
    return 0


def main(argv: list[str]) -> int:
    drawn = "--js" in argv
    argv = [a for a in argv if a != "--js"]
    if not argv or (argv[0] != "batches" and len(argv) < 2):
        print(__doc__)
        return 2
    command, codes, everything = argv[0], argv[1:], listed()
    if command == "batches":
        batches(everything)
    elif unknown := [c for c in (codes[:1] if command == "fetch" else codes) if c not in everything["kommuner"]]:
        print(f"no kommune has the code {', '.join(unknown)}")
        return 2
    elif command == "sheet":
        sheet(codes[0], everything)
    elif command == "fetch":
        said = [fetch(codes[0], url, drawn) for url in codes[1:]]
        print("\n".join(said))
        return int(any(s.startswith("NOT READ") for s in said))
    elif command == "fetch-draft":
        wanted = {s["url"].split("#")[0] if "framsikt.net" in s["url"] else s["url"] for s in draft_of(codes[0])["own_sources"].values()}
        for url in sorted(wanted):
            print(url, "\n  ", fetch(codes[0], url, drawn))
    elif command == "check":
        wrong = 0
        for code in codes:
            _, faults, look = judge(code, figures_for(sorted({code, *neighbours_in(draft_of(code))})), everything)
            wrong += bool(faults)
            print(f"== {code} {everything['kommuner'][code]['name']}: {'FAULTS' if faults else 'PASS'}")
            for text in faults:
                print("  ! " + text)
            for text in look:
                print("  ? " + text)
        return int(bool(wrong))
    elif command == "show":
        show(codes[0], everything)
    elif command == "changed":
        changed(codes[0], everything)
    elif command == "add":
        return add(codes, everything)
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    try:
        code = main(sys.argv[1:])
        sys.stdout.flush()
    except BrokenPipeError:  # read through head: the rest is not wanted
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        code = 0
    sys.exit(code)
