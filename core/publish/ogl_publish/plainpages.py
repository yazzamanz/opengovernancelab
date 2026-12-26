"""The portal's content as plain pages, for a reader that runs no script (an AI assistant that fetches an address).

The portal is one page with addresses after ``#``. A tool that only fetches gets the frame and none of the content, and
many assistants may follow only addresses they have been shown, so a list of data files is not enough for them either.
This module writes the same build as ordinary pages under ``les/``, linked from the front page itself:

    les/index.html                 where to begin, and how an address after # is found here
    les/kommuner.html              every kommune with figures            les/kommune/<number>.html
    les/tjenester.html             the draft service types               les/tjeneste/<id>.html
    les/tjenesteomrader.html       service areas with cost and users     les/tjenesteomrade/<id>.html, les/kostnad/<line>.html
    les/drift.html                 what each service costs to run, apart from what is paid out
    les/lover.html                 laws by first letter                  les/lover-<letter>.html
    les/forskrifter.html           regulations by year                   les/forskrifter-<year>.html
    les/dokument/<id>.html         one law or regulation with its text; a long one goes on in <id>-2.html and so on
    les/lovlab.html                what Lovlab shows, and the sum it does
    les/stortinget.html            law decisions                         les/lovvedtak/<id>.html
    les/skjemaer.html              reporting forms by owner              les/skjemaer/<number>.html
    les/utdaterte-henvisninger.html  possible outdated references in laws   les/utdaterte-henvisninger-forskrifter-<n>.html
    les/mulige-feil.html           possible faults in the rules, those that matter most   les/mulige-feil-<body>.html
    les/rapportering.html, les/plikter.html, les/endringer.html, les/kommende-endringer.html, les/om-dataene.html,
    les/om-prosjektet.html, les/slik-er-det-bygget.html

It reads the JSON files ``export`` has just written and nothing else, so a page cannot say something else than the data
does. No model is asked anything here: the texts one has written about the coming changes are in the data, and stand here with
their own mark before them. The only sums are the counts a page names. Drafts keep the words "Ikke
validert" beside them. Every link between the pages is followed before the folder is given out; one that leads nowhere
stops the export.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from html import escape
from pathlib import Path
from typing import Any, Callable, Iterable
from urllib.parse import quote, urldefrag

from .api import section_head, section_own_title
from .build import NOT_PROTECTED, OPEN_DOCUMENTS, PUBLIC_STATEMENTS, licence_stated
from .steps.stategrants import CHANGES as GRANT_CHANGES

FOLDER = "les"
PART_CHARACTERS = 60_000  # of law text on one page; assistants cut a long page, so a long law is given in parts
SHORT_CHARACTERS = 5_000  # a document without sections is given whole on its year's page up to this length
WITHHELD = "Teksten vises ikke, fordi den kan navngi privatpersoner"
REFERRING = 10            # documents named as referring to one section; the rest are counted
NAMED = 40                # regulations named under one section; the rest are counted
CHANGES = 200
DRAFT = "[Ikke validert]"
ROLE = {"right": "rettigheten", "duty": "plikten", "responsibility": "hvem som har ansvaret", "procedure": "saksbehandlingen",
        "may": "noe kommunen kan gjøre", "purpose": "formålet"}  # services.js ROLE
OUTDATED_ROWS = 200       # possible outdated references in regulations on one page
OUTDATED_REASON = {       # outdated.js REASON and NOT_FOUND; a test holds the two alike
    "document_repealed": "Loven eller forskriften lenken går til, er opphevet", "section_repealed": "Paragrafen lenken går til, er opphevet",
    "chapter_repealed": "Kapitlet lenken går til, er opphevet", "document_not_in_packs": "Loven eller forskriften lenken går til, finnes ikke i dataene våre",
    "section_not_found": "Paragrafen lenken går til, ble ikke funnet", "ledd_not_found": "Leddet lenken går til, ble ikke funnet"}
OUTDATED_NOT_FOUND = {
    "document_not_in_packs": "Det betyr ikke at den er opphevet. Det kan være en lokal forskrift, en endringslov eller noe som ble opphevet før 2001.",
    "section_not_found": "Loven finnes, men programmet fant ingen paragraf med dette nummeret.", "ledd_not_found": "Paragrafen finnes, men programmet talte færre ledd i den."}
OUTDATED_ANSWER = {"outdated": "utdatert", "right": "riktig som den står", "unsure": "usikker"}  # outdated.js CHECKED
FAULT_TYPE = {"instruks": "Instruks", "logikk": "Logikk", "tall": "Tall", "henvisning": "Henvisning", "ordlyd": "Ordlyd", "navn": "Navn på organ"}  # faults.js FAULT_TYPES; a test holds the four alike
FAULT_WEIGHT = {1: "Kan gi feil svar", 2: "Sender leseren feil", 3: "Bør ryddes"}  # faults.js FAULT_WEIGHTS
FAULT_BASIS = {"source_says": "Kilden sier det selv", "text_shows": "Teksten viser det", "models_agree": "KI mener det"}  # faults.js FAULT_BASES
FAULT_STATE = {"open": "Står der fortsatt", "text_changed": "Teksten er endret", "fixed": "Rettet", "not_a_fault": "Ikke en feil likevel"}  # faults.js FAULT_STATES
MONTHS = ("januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember")
LEVEL = {"kommune": "kommunen", "fylkeskommune": "fylkeskommunen"}
# Why the content may be used where the publisher states no licence: the same words as REUSE_GROUNDS and OUR_READING in the
# portal's core.js, and a test holds them together.
REUSE_GROUNDS = {
    PUBLIC_STATEMENTS: "forslag og uttalelser fra offentlige organer om loven og hvordan den brukes, er uten opphavsrett (åndsverkloven § 14), og dokumentene er åpne (offentleglova § 7)",
    OPEN_DOCUMENTS: "dokumenter fra offentlige organer er åpne (offentleglova § 7)",
    NOT_PROTECTED: "lover, forskrifter, vedtak og rettsavgjørelser er uten opphavsrett (åndsverkloven § 14)",
}
OUR_READING = "Dette er vår lesning av loven, ikke en juridisk vurdering."
# Where a reader opens each source, as core.js SOURCE_PAGES has it (issue #435); a test holds the two lists alike.
SOURCE_PAGES = [
    ("lovdata", "Lovdata", "https://api.lovdata.no/"),
    ("brreg-oppgaveregisteret", "Oppgaveregisteret", "https://data.brreg.no/oppgaveregisteret/oppslag/"),
    ("brreg-kor", "Kommunalt rapporteringsregister", "https://data.brreg.no/kommunalt-rapporteringsregister/oppslag/rapporteringsplikter"),
    ("ssb-kostra", "SSB, KOSTRA", "https://www.ssb.no/offentlig-sektor/kostra"),
    ("ssb", "SSB, Statistikkbanken", "https://www.ssb.no/statbank"),
    ("stortinget", "Stortinget", "https://data.stortinget.no/"),
    ("dfo", "DFØ, statsregnskapet", "https://statsregnskapet.dfo.no/"),
    ("regjeringen.no", "Regjeringen.no, høringer", "https://www.regjeringen.no/no/dokument/hoyringar/id1763/"),
    ("ministry-circulars", "Regjeringen.no, rundskriv", "https://www.regjeringen.no/no/dokument/lover_regler/rundskriv/id1762/"),
    ("fdk", "Felles datakatalog", "https://data.norge.no/nb/services"),
    ("helsedirektoratet", "Helsedirektoratet", "https://www.helsedirektoratet.no/rundskriv"),
    ("udir", "Utdanningsdirektoratet", "https://www.udir.no/regelverk-og-tilsyn/"),
    ("nav_no", "Nav", "https://www.nav.no/samarbeidspartner/tolkning-sosialtjenesteloven"),
    ("bufdir", "Bufdir", "https://www.bufdir.no/fagstotte/produkter/"),
    ("kudos", "Kudos (DFØ)", "https://kudos.dfo.no/"),
    ("dibk", "DiBK, sjekklister for byggesak", "https://sjekkliste-bygg.ft.dibk.no/"),
    ("domstol", "Høyesterett", "https://www.domstol.no/no/hoyesterett/avgjorelser/"),
    ("klimaservicesenter", "Norsk klimaservicesenter", "https://klimaservicesenter.no/kss/klimaprofiler/kommunevise-klimaprofiler"),
    ("dsb-kommuneundersokelsen", "DSB, Kommuneundersøkelsen", "https://www.dsb.no/ros-og-beredskap/kommuner/kommuneundersokelsen/"),
    ("folkehelsestatistikk", "Helsedirektoratet, folkehelsestatistikk", "https://statistikk.fhi.no/nokkel"),
    ("kommune_own_sites", "Kommunenes egne nettsteder", "https://github.com/yazzamanz/opengovernancelab/blob/main/core/publish/sources/kommune_sources.jsonl"),
    ("circulars_read", "Rundskriv og veiledere lest av KI", "https://github.com/yazzamanz/opengovernancelab/blob/main/docs/lab/2026-12-22-circular-requirements.md"),
]
DIBK_LISTS = "https://sjekkliste-bygg.ft.dibk.no/"
# The places in page.html that hold the way in. Only an export fills them; the page served beside the API has no plain pages.
# The main area is matched empty: the page's script takes anything in it, a comment too, for a view that is already drawn.
# The portal puts one of these pages before the # in its own address (share.js ``plainInAddress``), so that a copied address also works for an
# assistant. In a browser this script, the pages' only one, sends such an address on to the portal. VIEWS are the views with a list for a page:
# the names in share.js PLAIN_LISTS, which a test holds alike and apart from the pages' own anchors.
VIEWS = ("catalogue", "changed-sections", "changes", "departementer", "duties", "form", "forms", "forms-outside", "kommende-endringer", "kommune", "kostra-functions", "lab", "law-decisions",
         "lover", "mulige-feil", "om-dataene", "om-prosjektet", "outdated-references", "produksjon", "service-areas", "service-types", "slik-er-det-bygget")
TO_THE_PORTAL = ('"use strict";\n// Sends a browser from an ordinary page to the portal\'s view of it, when the address names one after #.\n'
                 f'if (/^#([a-z-]+\\/.|({"|".join(VIEWS)})$)/.test(location.hash)) location.replace(new URL("../", document.currentScript.src) + location.hash);\n')
HEAD_MARK, MAIN_MARK = "<!-- plain pages: head -->", '<main id="view" class="wrap" tabindex="-1"></main>'
STYLE = ("body{font:1rem/1.6 system-ui,sans-serif;max-width:60rem;margin:0 auto;padding:1rem;color-scheme:light dark}table{border-collapse:collapse}"
         "th,td{border:1px solid;padding:.25rem .5rem;text-align:left;vertical-align:top}.wide{overflow-x:auto}a,p,li{overflow-wrap:anywhere}"
         '@media screen{a[target="_blank"]::after{content:"\\00a0↗";content:"\\00a0↗" / " (åpnes i nytt vindu)"}}')


class PlainPageError(RuntimeError):
    """A link between the plain pages leads nowhere."""


def number(value: Any) -> str:
    """1234567.5 -> "1 234 567,5"; a figure the source does not give is said so, never shown as nought."""
    if value is None:
        return "ikke oppgitt"
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return f"{value:,}".replace(",", " ").replace(".", ",").replace("-", "−")


def day(value: str | None) -> str:
    match = re.match(r"(\d{4})-(\d{2})-(\d{2})", value or "")
    return f"{int(match[3])}.{int(match[2])}.{match[1]}" if match else "ukjent dato"


def ai_wrote(rows: Iterable[dict[str, Any]]) -> str:
    """Which model wrote these service types, and on which day, each pair once: lists.js aiWrote (AGENTS.md rule 4)."""
    return "; ".join(dict.fromkeys(f"{escape(r['generated_by']['model'])} {escape(r['generated_by']['version'])}, {day(r['drafted'])}" for r in rows))


def slug(identifier: str) -> str:
    """The last part of an id as a file name: ``service_area:helsestasjon-skolehelse`` -> ``helsestasjon-skolehelse``."""
    return re.sub(r"[^A-Za-z0-9_-]+", "-", identifier.split(":", 1)[-1])


def doc_name(title: str | None, short: str | None) -> str:
    return (short.split(" – ")[0] if short else title) or "uten tittel"


def group_words(group: str | None) -> str:
    match = re.fullmatch(r"group:age:(\d+)(?:-(\d+)|(\+))?", group or "")
    if not match:
        return group or ""
    return f"{match[1]} år og eldre" if match[3] else f"{match[1]}–{match[2]} år" if match[2] else f"{match[1]} år"


def in_force_words(state: str | None, following: str | None, kind: str, decree: dict[str, Any] | None) -> str:
    """The words core.js ``inForceWords`` gives: a law that is passed and not in force is never named without them."""
    decree = decree or {}
    if state == "not_in_force":
        if decree.get("state") == "set":
            return ("Delvis satt i kraft" if decree.get("in_part") else "Helt eller delvis satt i kraft") + f" ved forskrift fra {day(decree.get('date'))}"
        begins = following or (decree.get("date") if decree.get("state") == "ahead" else None)
        return ("Vedtatt, ikke i kraft" if kind == "law" else "Ikke i kraft") + (f" før {day(begins)}" if begins else "")
    return "Bare delvis i kraft" if state == "in_force_in_part" else ""


def outward(page: str) -> str:
    """The page with every link to another site opening in a window of its own, as core.js ``outward`` does in the portal (issue #710)."""
    return re.sub(r'<a (href="https?://[^"]*")>', r'<a \1 target="_blank" rel="noopener">', page)


def a(href: str, words: str) -> str:
    return f'<a href="{escape(href)}">{escape(words)}</a>'


def whole(address: str | None) -> str:
    """The address with ``https://`` where the source leaves it out ("www.altinn.no"), as front.js ``whole``."""
    address = address or ""
    return "https://" + address if re.fullmatch(r"([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}([/?#]\S*)?", address, re.I) else address


def link_note(address: str, noted: dict[str, dict[str, Any]]) -> tuple[bool, str] | None:
    """Whether an address out is still a link, and what is to be said of it, in the words of front.js ``linkNote`` (issue #424)."""
    if not re.fullmatch(r"https?://[^\s/]+\S*", whole(address), re.I):
        return False, "Kilden oppgir ikke en hel nettadresse, så dette er ikke en lenke."
    row = noted.get(address)
    if not row:
        return None
    seen, status = f" da vi sjekket den {day(row['checked_on'])}.", row["http_status"] or 0
    of_link = seen.replace("den", "lenken", 1)
    if row["verdict"] == "dead":
        return False, f"Lenken svarte {status}{seen}"
    if row["verdict"] == "moved_home":
        return True, "Lenken førte til forsiden av et nettsted" + seen
    if row["verdict"] == "unclear":
        return True, (f"Lenken svarte {status}" if status >= 400 else "Det var uklart om lenken førte til riktig side") + seen
    return True, (f"Nettstedet svarte med feil {status}" if status >= 500 else "Vi kom ikke fram til siden") + of_link


def p(*parts: str) -> str:
    return "<p>" + "".join(parts) + "</p>"


def ul(items: Iterable[str]) -> str:
    return "<ul>\n" + "\n".join(f"<li>{i}</li>" for i in items) + "\n</ul>"


def table(caption: str, heads: list[str], rows: Iterable[list[str]], source: str = "") -> str:
    """A table of cells that are already markup. ``source`` is markup too, and ends the caption in brackets: the link to where the figures are from."""
    body = "\n".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
    return (f'<div class="wide"><table><caption>{escape(caption)}{f" ({source})" if source else ""}</caption><thead><tr>' + "".join(f'<th scope="col">{escape(h)}</th>' for h in heads)
            + f"</tr></thead>\n<tbody>{body}</tbody></table></div>")


def source_line(pages: _Pages, source: dict[str, Any]) -> str:
    """One source: its own attribution with each SSB table opened by its number, the licence where the publisher states one
    and else the ground for using it (AGENTS.md rule 6), and the way to it."""
    said = escape(re.sub(r"\.?$", ".", source.get("attribution") or source["source"], count=1))   # what follows is a sentence of its own
    if said.startswith("Kilde: Statistisk sentralbyrå"):
        said = re.sub(r"\b(\d{5})\b", lambda m: pages.web(f"https://www.ssb.no/statbank/table/{m[1]}", m[1]), said)
    licence = re.sub(r"\s*\([^)]*\)\s*$", "", source["licence"]) if licence_stated(source.get("licence")) else ""
    ground = REUSE_GROUNDS.get(source.get("reuse_basis") or "")
    place = next(((name, href) for key, name, href in SOURCE_PAGES if key in str(source["source"])), None)
    return said + (f" Lisens: {escape(licence)}." if licence else "") + (f" Vi kan bruke innholdet fordi {ground}. {OUR_READING}" if ground else "") + (" " + pages.web(place[1], f"Åpne kilden: {place[0]}") + "." if place else "")


def ssb_table(pages: "_Pages", number: str, more: str = "") -> str:
    """An SSB table named on a page, as a link to that table in Statistikkbanken (issue #701); ``source_line`` opens the same address."""
    return pages.web(f"https://www.ssb.no/statbank/table/{number}", f"SSB, tabell {number}") + escape(more)


class _Pages:
    """The pages of one build. Paths are from ``les/``; a link is written from the page it stands on."""

    def __init__(self, out: Path) -> None:
        self.out, self.root = out, out / FOLDER
        self.build = self.data("build.json")
        dates = self.build["build"].get("law_data_as_of") or {}
        self.as_of = f"Lover per {day(dates.get('laws'))}, forskrifter per {day(dates.get('regulations'))}"
        self.anchors: dict[str, set[str]] = {}
        self.links: list[tuple[str, str]] = []
        self.section_page: dict[str, str] = {}
        self.document_page: dict[str, str] = {}
        self.noted = {row["url"]: row for row in self.data("links_noted.json", [])}  # what the link check saw, where the build has it

    def data(self, name: str, default: Any = None) -> Any:
        path = self.out / "data" / name
        return json.loads(path.read_text("utf-8")) if path.is_file() or default is None else default

    def to(self, here: str, there: str, words: str) -> str:
        self.links.append((here, there))
        return a("../" * here.count("/") + there, words)

    def web(self, href: str | None, words: str) -> str:
        """A link out. One that was dead when last asked is text with the day and the address, as on the portal."""
        if not href:
            return escape(words)
        note = link_note(href, self.noted)
        if note is None:
            return a(whole(href), words)
        return a(whole(href), words) + f" ({escape(note[1].rstrip('.'))})" if note[0] else f"{escape(words)} ({escape(note[1])} Adressen er <code>{escape(href)}</code>)"

    def section(self, here: str, section_id: str | None, words: str) -> str:
        there = self.section_page.get(section_id or "")
        return self.to(here, there, words) if there else escape(words) + " (finnes ikke i dataene våre)"

    def portal(self, here: str, hash_: str, words: str) -> str:
        return a("../" * (here.count("/") + 1) + "#" + hash_, words)

    def file(self, here: str, name: str) -> str:
        return a("../" * (here.count("/") + 1) + "data/" + name, "data/" + name)

    def write(self, here: str, title: str, body: list[str], says: Iterable[str] = (), see: str | None = None, files: Iterable[str] = ()) -> None:
        """One page. ``says`` names the kinds in build.json whose sources and caveats go with it; ``see`` is the portal's own view of it."""
        says = list(says)
        if {"section", "references"} & set(says):  # build.json has the law's caveats under these and its sources under one name
            says.append("law_graph")
        sources = dict.fromkeys(source_line(self, s) for kind in says for s in self.build["provenance"].get(kind, []))
        caveats = dict.fromkeys(c for kind in says for c in self.build["caveats_nb"].get(kind, []))
        top = "../" * (here.count("/") + 1)
        foot = [p(escape(self.as_of), ". Forvaltningstvilling Norge er et privat initiativ og et åpent kildekodeprosjekt, ikke en offentlig tjeneste.")]
        if see is not None:
            foot.append(p("I portalen, for en nettleser: ", self.portal(here, see, "åpne visningen"), "."))
        if files:
            foot.append(p("Dataene bak siden: ", ", ".join(self.file(here, f) for f in files), "."))
        if sources:
            foot.append("<h2>Kilder</h2>\n" + ul(sources))
        if caveats:
            # A caveat that names an SSB table by its number opens it there, as the page's own lines do (issue #701).
            foot.append("<h2>Forbehold</h2>\n" + ul(re.sub(r"\btabell (\d{5})\b", lambda m: self.web(f"https://www.ssb.no/statbank/table/{m[1]}", m[0]), escape(c)) if "SSB" in c else escape(c) for c in caveats))
        foot.append(p("Gjengir du noe herfra, så behold merket «Ikke validert» der det står, og oppgi kilden og datoen."))
        text = "\n".join([
            "<!doctype html>", '<html lang="nb">', "<head>", '<meta charset="utf-8">', '<meta name="viewport" content="width=device-width, initial-scale=1">',
            f'<script src="{"../" * here.count("/")}portal.js"></script>',
            f'<link rel="icon" href="{"../" * (here.count("/") + 1)}favicon.svg" type="image/svg+xml">', f"<title>{escape(title)} – Forvaltningstvilling Norge</title>", f"<style>{STYLE}</style>", "</head>", "<body>",
            "<nav>" + a(top, "Forvaltningstvilling Norge") + " · " + self.to(here, "index.html", "Innholdet som vanlige sider") + "</nav>",
            "<main>", f"<h1>{escape(title)}</h1>", *(b for b in body if b), "</main>", "<footer>", *foot, "</footer>", "</body>", "</html>", ""])
        self.anchors[here] = set(re.findall(r' id="([^"]+)"', text))
        path = self.root / here
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(outward(text), "utf-8")

    def check(self) -> None:
        lost = sorted({f"{here} -> {there}" for here, there in self.links
                       if urldefrag(there)[0] not in self.anchors or (urldefrag(there)[1] and urldefrag(there)[1] not in self.anchors[urldefrag(there)[0]])})
        if lost:
            raise PlainPageError(f"{len(lost)} link(s) between the plain pages lead nowhere: " + "; ".join(lost[:10]))


def _names_line(pages: Any, document: dict[str, Any], row: dict[str, Any]) -> list[str]:
    """Where a name is taken out of the text: that it is, why, and where to read the whole, in the words of the portal's own page (issue #546)."""
    if not row.get("names_left_out"):
        return []
    address = row.get("lovdata_url") or document.get("eli")
    return [p(("Et navn er tatt ut av teksten her, fordi det kan tilhøre en privatperson." if row["names_left_out"] == 1
               else "Navn er tatt ut av teksten her, fordi de kan tilhøre privatpersoner.") + " Der står det «[navn utelatt]». ",
              pages.web(address, "Les hele teksten hos Lovdata") if address else "Hele teksten står hos Lovdata.")]


def _document_page(document_id: str) -> str:
    return "dokument/" + document_id.replace(":", "-") + ".html"


def _picture_line(pages: Any, document: dict[str, Any], row: dict[str, Any]) -> list[str]:
    """Where the source has a picture: that it is not here, and where to see it, in the words of the portal's own page (issue #516)."""
    if not row.get("pictures") or row.get("withheld"):
        return []
    many, address = row["pictures"] > 1, row.get("lovdata_url") or document.get("eli")
    see = f"Se {'dem' if many else 'det'} hos Lovdata"
    return [p(f"Her har {'loven' if document['kind'] == 'law' else 'forskriften'} {number(row['pictures']) + ' bilder eller figurer' if many else 'et bilde eller en figur'} som ikke vises her. ",
              pages.web(address, see) if address else see + ".")]


OUTSIDE_AT = "utenfor-paragrafene"  # where the last page of a document names what stands outside its sections


def _later_lines(row: dict[str, Any], to_list: Callable[[str], str]) -> list[str]:
    """Text from an EU act that is to be followed only from a later date: which act and which date, as the regulation's own list says (issue #544).

    ``to_list`` gives the link to the list with that id, as markup, as the portal's own page links to it. The list itself has no such
    line above it: there the mark stands before the entry for the act, not before text from it, and the list says the same itself (issue #628)."""
    return [p(f"►{a['mark']} viser tekst fra {escape(a['act'][0].lower() + a['act'][1:])}. "
              + (f"Den skal følges i EØS fra {day(a['followed_from'])}, etter listen over rettsakter i forskriften." if a["followed_from"]
                 else "Listen over rettsakter i forskriften sier ikke fra hvilken dato den skal følges i EØS."), " ", to_list(a["list_id"]), ".")
            for a in row.get("later_acts") or [] if a["list_id"] != row["id"]]


def _without_sections(year: str) -> str:
    """One page a year for the documents that have no sections: 1,299 in the pinned packs, whose own pages would take a tenth of the folder's files."""
    return f"dokument/uten-paragrafer-{year}.html"


def _section_name(row: dict[str, Any]) -> str:
    own = section_own_title(row["number"], row["title"])
    return section_head(row["number"]) + (f". {own}" if own else "")


def _basis_name(row: dict[str, Any]) -> str:
    return doc_name(row["document_title"], row["document_short_title"]) + " " + section_head(row["section_number"])


def _in_parts(sections: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    parts: list[list[dict[str, Any]]] = [[]]
    size = 0
    for section in sections:
        length = len(section["text"] or "")
        if parts[-1] and size + length > PART_CHARACTERS:
            parts.append([])
            size = 0
        parts[-1].append(section)
        size += length
    return parts


def _documents(pages: _Pages, documents: list[list[Any]], starts: set[str]) -> dict[str, dict[str, int]]:
    """Every law and regulation with its text. Gives, for the sections in ``starts``, what Lovlab counts on them."""
    titles = {d[0]: doc_name(d[3], d[4]) for d in documents}
    on_section: dict[str, list[str]] = defaultdict(list)  # what the build ties to a section, as markup for the page it stands on
    types, duties = pages.data("service_types.json", []), pages.data("duties.json", [])
    forms: dict[str, set[str]] = defaultdict(set)
    for link in pages.data("form_links.json", []):
        if link["to_kind"] == "section" and link["to_id"]:
            forms[link["to_id"]].add(link["form_id"])
    here = "dokument/x.html"  # every page of a document lies in the same folder, so a link reads the same from each
    for t in types:
        for basis in {b["section_id"]: b for b in t["legal_basis"] if b["section_id"]}.values():
            on_section[basis["section_id"]].append("Tjeneste KI har koblet til paragrafen ut fra teksten i den: " + pages.to(here, f"tjeneste/{slug(t['id'])}.html", t["label"]) + f" (skrevet av KI: {ai_wrote([t])}) {DRAFT}")
    for duty in duties:
        said = "; ".join(f"«{s['sentence']}»" for s in duty["statements"])
        on_section[duty["section_id"]].append(f"Kandidat til plikt for kommunen, funnet av et program {DRAFT}: {escape(said)}")
    with_duty = {d["section_id"] for d in duties}
    bare: dict[str, list[str]] = defaultdict(list)  # year -> the documents without sections, as entries on one page
    for d in documents:
        pages.document_page[d[0]] = _document_page(d[0]) if d[5] else f"{_without_sections(d[2][:4])}#{d[0].replace(':', '-')}"
    counted: dict[str, dict[str, int]] = {}
    for key, kind, lov_id, title, short, *_ in documents:
        whole = pages.data(f"doc/{key.replace(':', '-')}.json")
        about, chapters = whole["document"], {c[0]: c[3] for c in whole["chapters"]}
        incoming: dict[str, list[list[Any]]] = defaultdict(list)
        for row in whole["referred_by"]:
            incoming[row[4]].append(row)
        parts, first = _in_parts(whole["sections"]), _document_page(key)
        names = [first if n == 1 else first.replace(".html", f"-{n}.html") for n in range(1, len(parts) + 1)]
        anchors: dict[str, str] = {}
        for name, part in zip(names, parts):
            taken: set[str] = set()
            for s in part:
                anchor = "paragraf-" + re.sub(r"[^A-Za-z0-9.-]+", "-", str(s["number"] or s["ordinal"]))
                if anchor in taken:  # a number can stand twice in one document
                    anchor += f"-nr-{s['ordinal']}"
                taken.add(anchor)
                anchors[s["id"]] = anchor
                pages.section_page[s["id"]] = f"{name}#{anchor}"
        state = in_force_words(about["in_force_state"], about["in_force_next"], kind, about.get("in_force_decrees"))
        head = [p(f"<strong>{escape(state)}.</strong>") if state else "",
                p(escape(title.rstrip(".")), ". ", "Lov" if kind == "law" else "Forskrift", f" {escape(lov_id)}. ", pages.web(about["eli"], "Åpne hos Lovdata"), ".")]
        intro = [p(f"{number(about['sections'])} paragrafer eller deler. {number(about['referred_by_others'])} henvisninger hit fra andre lover og forskrifter.")]
        if whole["last_change"]:
            intro.append(p("Sist endret ved ", escape(", ".join(c["act_href"] for c in whole["last_change"])), f", gjelder fra {day(whole['last_change'][0]['in_force'])}."))
        origin = (whole.get("origins") or {}).get(key)
        if origin and origin.get("law_decision"):
            intro.append(p("Vedtatt i Stortinget: ", pages.web(origin["law_decision_url"], origin["law_decision"]), f". Forslaget: {escape(origin['proposal'])}." if origin.get("proposal") else "."))
        if len(parts) > 1:
            intro.append(p(f"Teksten er lang og står på {len(parts)} sider. Innhold:"))
            intro.append(ul(pages.to(name, pages.section_page[s["id"]], _section_name(s)) for name, part in zip([first] * len(parts), parts) for s in part))
        outside = whole.get("outside_texts") or []  # annexes and the like: named here, and their words are in a data file of their own (issue #515)
        outside_file = [f"outside_text/{key.replace(':', '-')}.json"] if any(o["characters"] for o in outside) else []
        if outside:
            intro.append(p(f"Dokumentet har også {number(len(outside))} vedlegg eller andre tekster utenfor paragrafene. De står ikke på disse sidene. Overskriftene står nederst på siste side"
                           + (", og teksten i datafilen som er lenket der." if outside_file else ".")))
        if not whole["sections"]:
            here = _without_sections(lov_id[:4])
            if not outside:
                words = [p("Vi har bare tittelen, ingen tekst.")]
            elif outside_file and sum(o["characters"] or 0 for o in outside) <= SHORT_CHARACTERS:
                said = pages.data(outside_file[0])["texts"]
                # A list of acts with a heading has an address of its own on the page, so that the words about a later date can link to it (issue #628);
                # a list without a heading is linked by the document's own entry.
                lists = {a["list_id"] for o in outside for a in o.get("later_acts") or []}
                spot = {o["id"]: f"{key.replace(':', '-')}-tekst-{o['ordinal']}" for o in outside if o["title"] and o["id"] in lists}
                at = {list_id: f' id="{anchor}"' for list_id, anchor in spot.items()}

                def to_list(list_id: str, here: str = here, spot: dict[str, str] = spot, entry: str = key.replace(":", "-")) -> str:
                    return pages.to(here, f"{here}#{spot.get(list_id, entry)}", "Se listen")
                words = [x for o in outside for x in ([f"<h3{at.get(o['id'], '')}>{escape(o['title'])}</h3>"] if o["title"] else [])
                         + _picture_line(pages, whole["document"], o) + _names_line(pages, whole["document"], o) + _later_lines(o, to_list)
                         + ([p(WITHHELD, ".")] if o["withheld"] else [p(escape(line)) for line in (said.get(o["id"]) or "").splitlines() if line.strip()])]
            else:
                words = [p("Teksten er ikke delt i paragrafer" + (" og er for lang for denne siden. Den står i datafilen" if outside_file else "") + "." + (f" Overskriftene: {_headings(outside)}." if any(o["title"] for o in outside) else ""))]
            bare[lov_id[:4]].append("\n".join([f'<h2 id="{key.replace(":", "-")}">{escape(titles[key])}</h2>', *(h for h in [*head, intro[1] if whole["last_change"] else ""] if h),
                                               *words, p("Dataene: ", ", ".join(pages.file(here, f) for f in [f"doc/{key.replace(':', '-')}.json", *outside_file]), ".")]))
            continue
        for n, (name, part) in enumerate(zip(names, parts), 1):
            body, chapter = [*head, *(intro if n == 1 else [p(pages.to(name, first, "Innhold og første side"))])], None
            for s in part:
                if s["chapter_id"] != chapter:
                    chapter = s["chapter_id"]
                    if chapters.get(chapter) and chapters[chapter] != "Uten kapittel":
                        body.append(f"<h2>{escape(chapters[chapter])}</h2>")
                body.append(f'<h3 id="{anchors[s["id"]]}">{escape(_section_name(s))}</h3>')
                if s["status"] != "in_force":
                    body.append(p("<strong>Paragrafen er merket som opphevet i kilden.</strong>"))
                # The list is a text outside the sections. Those are named at the foot of the document's last page, with the data file that has their words.
                body += _picture_line(pages, whole["document"], s) + _later_lines(s, lambda _: pages.to(name, f"{names[-1]}#{OUTSIDE_AT}", "Listen står blant tekstene utenfor paragrafene"))
                body += [p(escape(line)) for line in (s["text"] or "Vi har ingen tekst for denne paragrafen.").splitlines() if line.strip()]
                rows = incoming.get(s["id"], [])
                under = sorted({r[1] for r in rows if r[0] == "HJEMLER"})
                citing = [r for r in rows if r[0] == "HENVISER_TIL"]
                refers = len({r[2] or r[1] for r in citing})
                tied = list(on_section.get(s["id"], []))
                if under:
                    tied.insert(0, f"Forskrifter som oppgir paragrafen som hjemmel ({number(len(under))}). Hjemmelen er oppgitt for hele forskriften, ikke for hver paragraf i den: " + ", ".join(pages.to(name, pages.document_page[u], titles[u]) for u in under[:NAMED] if u in titles)
                                + (f" og {number(len(under) - NAMED)} til i datafilen" if len(under) > NAMED else ""))
                if refers:
                    tied.append(_who_refers(pages, name, key, citing, refers, titles))
                if forms.get(s["id"]):
                    tied.append(f"Rapporteringsskjemaer som oppgir paragrafen som lovhjemmel: {number(len(forms[s['id']]))}")
                if s["lovdata_url"]:
                    tied.append(pages.web(s["lovdata_url"], "Paragrafen hos Lovdata"))
                if tied:
                    body.append(ul(tied))
                if s["id"] in starts:
                    counted[s["id"]] = {"under": len(under), "refers": refers, "forms": len(forms.get(s["id"], ()))}
            if n < len(parts):
                body.append(p(pages.to(name, names[n], "Neste side")))
            elif outside:
                body.append(f'<h2 id="{OUTSIDE_AT}">Vedlegg og annen tekst utenfor paragrafene</h2>')
                body.append(p(_headings(outside), "."))
            pages.write(name, titles[key] + (f", side {n} av {len(parts)}" if len(parts) > 1 else ""), body,
                        ["section"] + (["document_duties" if kind == "law" else "document_duties_in_regulations"] if any(s["id"] in with_duty for s in part) else []),
                        f"document/{quote(key, safe='')}", [f"doc/{key.replace(':', '-')}.json", *(outside_file if n == len(parts) else [])])
    for year, entries in bare.items():
        pages.write(_without_sections(year), f"Dokumenter fra {year} uten paragrafer", [p(f"{number(len(entries))} dokumenter fra {year} som ikke er delt i paragrafer."), *entries], ["section"])
    return counted


def _who_refers(pages: _Pages, here: str, own: str, citing: list[list[Any]], count: int, titles: dict[str, str]) -> str:
    """The provisions that refer to a section, by document: its own first, then laws, then regulations. A link outside the sections is said to be so."""
    places: dict[str, dict[str, None]] = defaultdict(dict)
    for _, document, _, at, _, _, *more in citing:
        marked, place = [*more, None, None][:2]
        where = {"remarks": "i merknadene", "outside_sections": "utenfor paragrafene"}.get(place or "") or section_head(at)
        places[document][where + (" (merket lenke: den kan gå til feil dokument)" if marked is not None else "")] = None   # core.js, issue #313
    in_order = sorted(places, key=lambda d: (d != own, not d.startswith("law:"), titles.get(d, "").lower(), d))
    said = [("samme dokument" if d == own else pages.to(here, pages.document_page[d], titles[d])) + " " + escape(", ".join(sorted(places[d], key=_natural)))
            for d in in_order[:REFERRING] if d in titles]
    rest = len(in_order) - REFERRING
    return (("Steder" if any(len(r) > 7 and r[7] for r in citing) else "Bestemmelser") + f" som viser hit ({number(count)}): " + "; ".join(said)
            + (f"; og {number(rest)} {'dokument' if rest == 1 else 'dokumenter'} til i datafilen" if rest > 0 else ""))


def _natural(words: str) -> list[tuple[int, str]]:
    """§ 2 before § 10."""
    return [(int(x), "") if x.isdigit() else (-1, x) for x in re.findall(r"\d+|\D+", words)]


def _headings(outside: list[dict[str, Any]]) -> str:
    """The headings of what stands outside the sections, as the source gives them; the words are in the data file."""
    said = [escape(" / ".join([*o["headings_above"], o["title"] or "uten overskrift"])) + (f" ({WITHHELD})" if o["withheld"] else "")
            for o in outside[:NAMED]]
    return "; ".join(said) + (f"; og {number(len(outside) - NAMED)} til i datafilen" if len(outside) > NAMED else "")


def _lists_of_documents(pages: _Pages, documents: list[list[Any]]) -> None:
    letters: dict[str, list[tuple[str, list[Any]]]] = defaultdict(list)
    years: dict[str, list[tuple[str, list[Any]]]] = defaultdict(list)
    for d in documents:
        name = doc_name(d[3], d[4])
        if d[1] == "law":
            initial = re.sub(r"^(lov|midlertidig lov)\s+(om|til)\s+", "", name.lower()).lstrip("«\" ")[:1]
            letters[initial if re.match(r"[a-zæøå]", initial) else "andre"].append((name, d))
        else:
            years[d[2][:4]].append((name, d))

    def item(here: str, name: str, d: list[Any]) -> str:
        state = in_force_words(d[9], d[10], d[1], d[11])
        return pages.to(here, pages.document_page[d[0]], name) + f" ({escape(d[2])})" + (f" [{escape(state)}]" if state else "")

    for plural, one, groups, words in (("Lover", "lover", letters, "etter første bokstav"), ("Forskrifter", "forskrifter", years, "etter året de er fra")):
        shown = sorted(groups, key=lambda k: (k == "andre", "abcdefghijklmnopqrstuvwxyzæøå".find(k[0]), k))
        ascii_name = {k: k.translate(str.maketrans({"æ": "ae", "ø": "oe", "å": "aa"})) for k in groups}
        for k in shown:
            here = f"{one}-{ascii_name[k]}.html"
            pages.write(here, f"{plural}: {k.upper() if len(k) == 1 else k}", [ul(item(here, name, d) for name, d in sorted(groups[k], key=lambda e: (e[0].lower(), e[1][0])))], ["section"])
        pages.write(f"{one}.html", f"{plural} {words}", [p(f"{number(sum(map(len, groups.values())))} {one} i Lovdatas åpne filer. Hver har en egen side med teksten; de uten paragrafer står samlet for hvert år."),
                    ul(pages.to(f"{one}.html", f"{one}-{ascii_name[k]}.html", k.upper() if len(k) == 1 else k) + f" ({number(len(groups[k]))})" for k in shown)], ["section"], "lover", ["documents.json"])


def _planning_note(area: dict[str, Any], line: dict[str, Any]) -> str:
    """core.js says this beside every figure for a group the law does not set (issue #221), and so do these pages."""
    if not line["group_id"] or not any(k["group_id"] == line["group_id"] and k["basis"] == "not_age_limited" for k in area["links"]):
        return ""
    return (f"Loven setter ingen aldersgrense for disse tjenestene. {group_words(line['group_id'])} er prosjektets eget valg av planleggingsgruppe; også yngre mottar "
            "tjenestene, og kostnaden gjelder brukere i alle aldre. Beløpet per innbygger i gruppen er derfor ikke det en eldre innbygger koster.")


PRODUCTION_HEADS = ["Tjeneste", "Betalt ut, 1000 kr", "Drift, 1000 kr", "Antall", "Drift per stykk, kr"]


def _production_row(service: dict[str, Any], figures: dict[str, Any]) -> list[str]:
    count = f"{number(figures['count'])} {service['count_label']}" if service["count_label"] and figures["count"] is not None else "ikke oppgitt"
    return [escape(service["label"]), number(figures["payouts"]) if service["payout_label"] else "ingen", number(figures["operations"]), escape(count), number(figures["kroner_per_unit"])]


def _production(pages: _Pages) -> None:
    """What each service costs to run, apart from what is paid out: the country. A kommune's own figures stand on its page."""
    services = pages.data("service_production.json", [])
    if not services:
        return
    notes = [p(f"<strong>{escape(s['label'])}.</strong> ", escape(" ".join(x for x in (s["note"], s["no_count_reason"]) if x))) for s in services if s["note"] or s["no_count_reason"]]
    pages.write("drift.html", "Hva det koster å drive tjenestene", [
        p("Drift er det kommunene bruker på å lage tjenesten. Det som betales ut til folk, står for seg. Drift per stykk er driften delt på det SSB teller."),
        p(f"Hvilke regnskapsposter og tellinger som hører til hver tjeneste, er prosjektets egen liste {DRAFT}."),
        p("Et lavt tall betyr ikke at tjenesten er god, og det er ikke en innsparing."),
        table(f"Alle kommuner med tall lagt sammen, regnskap {services[0]['year']} (SSB KOSTRA) {DRAFT}", PRODUCTION_HEADS, [_production_row(s, s) for s in services]),
        "<h2>Hva tallene omfatter</h2>", *notes, p(pages.to("drift.html", "kommuner.html", "Velg en kommune"), " for å se dens egne tall.")], ["service_production"], "produksjon/alle", ["service_production.json"])


# kommune.js ECONOMY, and ki.js KI_STATEMENTS; a test holds both alike.
ECONOMY = {"net_operating_result": ("Netto driftsresultat", "Det som er igjen av inntektene når driften, renter og avdrag er betalt."),
           "free_reserve": ("Disposisjonsfond", "Penger kommunen har satt av og kan bruke fritt."),
           "net_loan_debt": ("Netto lånegjeld", "Langsiktige lån uten pensjonsforpliktelser, fratrukket utlån og lån som ikke er brukt ennå.")}
KI_STATEMENTS = {"fakta": "Gjengitt av KI", "analyse": "Analyse fra KI", "forslag": "Forslag fra KI"}


# The lines under "Dette er KI usikker på" are plain words in the drafts, with no facts of their own (issue #701). The page says so where they stand,
# and each line says it again, since a tool may quote one line alone. Every other line marked as KI's has "(Kilde: …)" with a link.
NOT_FOUND_OUT = "Dette har KI ikke funnet ut. Linjene under har derfor ingen egen kilde."
NO_SOURCE = "(Ingen kilde: dette har KI ikke funnet ut)"
WRITTEN_BY_KI = "[Skrevet av KI]"  # before a heading: it names what follows and states nothing of its own


def _council_unread(told: dict[str, Any]) -> str:
    """The same words as brief.js councilUnread: the text rests on a proposal, or on no budget, since the council's own decision could not be read."""
    dated = f", datert {day(told['dated'])}" if told["dated"] else ""
    rest = (f"KI har i stedet lest {escape(told['read'])}{dated}. Det som står om budsjettet her, er forslag, og kan være endret." if told["read"]
            else "KI har heller ikke lest noe forslag til budsjett for 2027.")
    return "Vi fikk ikke lest kommunestyrets eget vedtak om budsjettet for 2027. " + rest


def _brief(pages: _Pages, brief: dict[str, Any], name: str, who: str = "kommunen", figures: str = "tall siden henter fra SSB") -> list[str]:
    """What a language model has written about one kommune, or one ministry, as brief.js shows it. Every line of it has its mark in front, since a tool
    may quote one line alone, and every statement has its sources after it. What the model is unsure of has no source, and says so."""
    facts = {f["id"]: f for f in brief["facts"]}
    by = f"{escape(brief['generated_by']['model'])} {escape(brief['generated_by']['version'])}, {day(brief['written_on'])}" + (f", endret av KI {day(brief['edited_on'])}" if brief.get("edited_on") else "")

    def source(fact: dict[str, Any], words: str = "") -> str:
        # A ministry's own sums give the portal's view of them as their address ("#departementer/<name>/budsjett"). On this page the same
        # figures stand under that heading, so the source is a link to it (issue #701); as an address out it would be no link at all.
        here = re.fullmatch(r"#departementer/[^/]+/([a-z]+)", fact["url"] or "")
        words = words or f"{fact['publisher']}: {fact['title']}"
        return a("#" + here[1], words) if here else pages.web(fact["url"], words)

    def said(kind: str, words: str, ids: Iterable[str]) -> str:
        sources = dict.fromkeys(source(facts[i]) for i in ids)
        return f"[{'Fakta' if kind == 'figure' else KI_STATEMENTS[kind]}] {words} (Kilde: {'; '.join(sources)})"

    def statement(s: dict[str, Any], title: str = "") -> str:
        return said(s["kind"], (f"{escape(title)}. " if title else "") + escape(s["text"]), s["facts"])

    body = [f'<h2 id="ki">Oppsummert av KI for {escape(name)} {DRAFT}</h2>',
            p(f"Skrevet av KI ({by}). Ingen har validert teksten. «Gjengitt av KI» er det kilden sier, med KI-ens ord. Analyser og forslag er KI-ens egne. Folk vurderer og bestemmer."),
            p(f"<strong>{statement(brief['headline'])}</strong>"), *([p(_council_unread(brief["council_unread"]))] if brief.get("council_unread") else []), ul(map(statement, brief["summary"])), f"<h3>Dette må {who} ta stilling til</h3>"]
    for d in brief["decisions"]:
        body += [f"<h4>{WRITTEN_BY_KI} {escape(d['title'])} ({escape(d['when'])})</h4>", p(statement(d["why"])), p("Alternativer fra ulike fag:"),
                 ul(said("forslag", f"{escape(o['field'])}: {escape(o['title'])}. For: {escape(o['gives'])} Mot: {escape(o['costs'])}", o["facts"]) for o in d["options"])]
    body.append("<h3>Dette endrer seg</h3>")
    for c in brief["changes"]:
        body += [f"<h4>{WRITTEN_BY_KI} {escape(c['title'])} ({escape(c['when'])}, {escape(c['status'])})</h4>", ul([statement(c["fact"]), statement(c["here"])])]
    body += ["<h3>Dette henger sammen</h3>", ul(statement(x, x["title"]) for x in brief["patterns"]),
             *(["<h3>Ideer: slik kan KI, digitalisering og enklere regler hjelpe</h3>",
                ul(said("forslag", f"{escape(i['title'])}. {escape(i['what'])} Gir: {escape(i['gives'])} Krever: {escape(i['needs'])}", i["facts"]) for i in brief["ideas"])] if brief.get("ideas") else []),
             "<h3>Dette er KI usikker på</h3>", p(NOT_FOUND_OUT), ul(f"[{KI_STATEMENTS['analyse']}] {escape(words)} {NO_SOURCE}" for words in brief["unsure"]),
             "<h3>Kildene</h3>", ul((f"[Regnestykke] {escape(f['statement'])} (Regnet ut av {source(f, f['publisher'])})" if f.get("calculated") else said("figure" if f["from"] == "build" else "fakta", escape(f["statement"]), [f["id"]])) + (f" ({figures})" if f["from"] == "build" else f" (lest {day(f['read_on'])})")
                                            for f in brief["facts"]),
             p(f"Slutt på teksten fra KI ({by}). {DRAFT}")]
    return body


STOPPED = {
    "system": "Systemet som kommunen bruker til møter og saker, stenger for programmer.",
    "leads_on": "Kommunens møteside fører videre til et system som stenger for programmer.",
    "own_site": "Kommunens nettsted stenger møtesiden for programmer.",
}


def _meetings(whole: dict[str, Any], name: str) -> list[str]:
    """The kommune's political meetings (issue #822), or in words that programs are turned away. Days are as they stood when the calendar was read."""
    rows = whole.get("meetings") or []
    stopped = next((own["stopped_by"] for own in whole.get("own_sources", []) if own["kind"] == "meetings" and own.get("stopped_by")), None)
    if not rows:
        return [p(f"{STOPPED[stopped]} Derfor kan vi ikke vise hvilke saker som kommer opp i {escape(name)}.")] if stopped else []

    def line(m: dict[str, Any]) -> str:
        count = f" {m['matters_listed']} {'sak' if m['matters_listed'] == 1 else 'saker'} på sakslisten." if m["matters_listed"] else ""
        few = f" {len(m['matters'])} av dem vises her: " + escape("; ".join(m["matters"])) + "." if m["matters"] else ""
        return f'<a href="{escape(m["url"])}">{escape(m["body"])}</a>, {m["held_on"]}{" kl. " + m["starts_at"].replace(":", ".") if m["starts_at"] else ""}.{count}{few}'
    coming, held = [m for m in rows if m["kind"] == "coming"], [m for m in rows if m["kind"] == "held" and m["matters"]]
    return [f'<h2 id="moter">Politiske møter i {escape(name)}</h2>', p(f"Lest i kommunens egen møtekalender {rows[0]['read_on']}. Møter kan være flyttet siden. Et program velger hvilke saker som vises {DRAFT}."),
            *([p("Neste møter:"), ul([line(m) for m in coming])] if coming else []), *([p("Nylig behandlet:"), ul([line(m) for m in held])] if held else [])]


def _preparedness(pages: _Pages, here: str, outlook: list[dict[str, Any]], name: str) -> list[str]:
    """What the kommune answered DSB on preparedness, and the sentence of law or advice the build ties to an answer (issue #636)."""
    asked = [m for m in outlook if m["topic"] == "preparedness"]
    if not asked:
        return []
    lines = []
    for m in asked:
        given = m["figures"][-1]
        beside = next((t for t in m["ties"] if given["text"] in t["answers"]), None)
        said = "" if beside is None else (f" {pages.section(here, beside['section_id'], _basis_name(beside))} sier: «{escape(beside['quote'])}»" if beside["kind"] == "law"
                                          else f' <a href="{escape(beside["url"])}">DSB</a> skriver: «{escape(beside["quote"])}»')
        lines.append(f"{escape(m['label'])}: <strong>{escape(given['text'] or given['mark'])}</strong>." + said)
    return ["<h2>Beredskap</h2>", p(f"Dette svarte {escape(name)} i ", f'<a href="{escape(asked[0]["page"])}">Kommuneundersøkelsen {asked[0]["figures"][-1]["period"]} fra DSB</a>. Svarene er kommunens egne, ikke funn fra tilsyn, og de er ikke bevis på at loven er brutt. '
                                      f"KI har koblet svarene til paragrafene og rådene {DRAFT}."), ul(lines)]


def _climate(pages: _Pages, here: str, outlook: list[dict[str, Any]], name: str) -> list[str]:
    """The climate the kommune is to plan for, as Norsk klimaservicesenter computes it for high emissions (issue #636)."""
    asked = [m for m in outlook if m["topic"] == "climate"]
    if not asked:
        return []
    read = next((s["retrieved_at"] for s in pages.build["provenance"].get("kommune", []) if s["source"] == "klimaservicesenter" and s.get("retrieved_at")), None)
    said = lambda m, f: escape(number(f["value"]) + (f" {m['unit']}" if m["unit"] else "") if f["value"] is not None else f["text"] or f["mark"])  # noqa: E731
    return ["<h2>Klima</h2>", p(f"Dette har {a(asked[-1]['page'], 'Norsk klimaservicesenter')} regnet ut for {escape(name)}{f', hentet {day(read)}' if read else ''}. Tallene er regnet ut med klimamodeller for høye utslipp i verden. "
                                "De er ikke målt, og de sier ikke hvordan været blir et bestemt år."),
            ul(f"{a(m['figures'][-1]['url'] or m['page'], m['label'])}: " + ", ".join(f"<strong>{said(m, f)}</strong> ({escape(f['period'])})" for f in m["figures"]) + (f". {escape(m['note'])}" if m["note"] else "") for m in asked),
            p(f"Dette skal kommunen gjøre med det. KI har valgt ut setningene {DRAFT}."),
            ul(f"{pages.section(here, t['section_id'], _basis_name(t))} sier: «{escape(t['quote'])}»" for m in asked for t in m["ties"])]


_MONTHS = ("januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember")


def _state_grants(pages: _Pages, grants: dict[str, Any], name: str) -> list[str]:
    """The state's general grant to the kommune after the vote, and how it came from the government's proposal."""
    year, more = grants["year"], grants["change"]
    free = grants["per_resident"] + grants["schools"]
    return [f'<h2 id="staten">Pengene fra staten i {year}</h2>',
            p(f"{escape(name)} får {number(round(grants['rammetilskudd'] / 1000, 1))} millioner kroner i rammetilskudd i {year}. Det er {number(round(abs(more) / 1000, 1))} millioner kroner {'mer' if more >= 0 else 'mindre'} enn i regjeringens forslag fra oktober. "
              f"Stortinget vedtok budsjettet {day(grants['voted_on'])}. Rammetilskudd er penger kommunen selv bestemmer over. Skatten kommer i tillegg."),
            p(f"Av endringene er {number(round(free / 1000, 1))} millioner kroner det departementet kaller styrking av frie inntekter. Resten er rettelsen av en feil i forslaget, og penger som følger av endringer i skatt, SFO og barnehage."),
            table(f"Fra forslaget til vedtatt rammetilskudd for {name} i {year}, 1 000 kroner", ["", str(year)],
                  [["Regjeringens forslag i oktober", number(grants["proposed"])], *([words, number(grants[key])] for key, words in GRANT_CHANGES.items() if grants[key]), ["Rammetilskudd etter vedtaket", number(grants["rammetilskudd"])]]),
            p("Kilde: ", pages.web(grants["annex_url"], f"vedlegg 1 til rundskriv {grants['circular']}"), " fra Kommunal- og distriktsdepartementet, og ", pages.web(grants["page_url"], "selve rundskrivet"), f", {day(grants['dated'])}.")]


def _health(outlook: list[dict[str, Any]], name: str) -> list[str]:
    """How people in the kommune are doing, beside the country, from Helsedirektoratet's statistics."""
    rows = []
    for m in (m for m in outlook if m["topic"] == "health"):
        last, country = m["figures"][-1], dict(m["country"])
        now = next((f for f in reversed(m["figures"]) if f["value"] is not None), last)   # a newer period without a figure is said beside it
        beside = country.get(now["period"])
        rows.append([f'<a href="{escape(m["page"])}">{escape(m["label"])}</a><br>{escape(m["asked"])}. {escape(m["note"] or "")}', escape(now["mark"]) if now["value"] is None else f'{number(now["value"])} {escape(m["unit"])}',
                     "–" if beside is None or now["value"] is None else f'{number(beside)} {escape(m["unit"])}', escape(now["period"]) + ("" if last is now else f'<br>{escape(last["period"])}: {escape(last["mark"])}')])
    return rows and ['<h2 id="folkehelse">Hvordan folk har det</h2>', table("Helsedirektoratets folkehelsestatistikk", ["Hva som er målt", name, "Landet", "Når"], rows),
                     p("Et tall sier ikke hvorfor det er slik, og ikke om tjenestene er gode eller dårlige. I små kommuner kan tallene svinge mye. Kommunen skal ha en skriftlig oversikt over folkehelsen (folkehelseloven § 5).")]


def _economy_and_residents(pages: _Pages, whole: dict[str, Any], name: str) -> list[str]:
    """SSB's key figures of the kommune's economy, and all its residents today and projected."""
    body, figures = [], {(f["figure"], f["year"]): f for f in whole["key_figures"]}
    years = sorted({y for (_, y), f in figures.items() if f["value"] is not None})
    if years:
        rows = [[escape(f"{words}, {who}"), *(number(figures[key, y][field]) if (key, y) in figures else "ikke oppgitt" for y in years)]
                for key, (words, _) in ECONOMY.items() for field, who in (("value", name), ("country", "landet"))]
        body += ['<h2 id="okonomi">Økonomien</h2>', table("Prosent av brutto driftsinntekter", ["Nøkkeltall", *years], rows, ssb_table(pages, "12143")),
                 ul(f"{words}: {means}" for words, means in ECONOMY.values()),
                 p("Dette er regnskap, ikke en prognose. Vi har ikke kommunens budsjetter for årene framover. Tallene sier ikke om økonomien er god eller dårlig.")]
    houses = [h for h in whole.get("buildings", ()) if h["maintenance_per_m2"] is not None]
    if houses:
        owned = [h for h in houses if h["owned_m2"]]
        body += ['<h2 id="bygg">Byggene kommunen eier</h2>',
                 table("Vedlikehold, kroner per kvadratmeter", ["", *(h["year"] for h in houses)], source=ssb_table(pages, "12051"), rows=
                       [[escape(who), *("ikke oppgitt" if h[field] is None else number(h[field]) for h in houses)] for who, field in ((name, "maintenance_per_m2"), ("Landet uten Oslo", "maintenance_per_m2_without_oslo"))]),
                 p(f"Kommunen eide {number(owned[-1]['owned_m2'])} kvadratmeter i {owned[-1]['year']} (", ssb_table(pages, "11906"), ").") if owned else "",
                 p("Tallet er fra driftsregnskapet, så oppussing som er ført som investering, er ikke med. Det sier ikke hvordan det står til med byggene.")]
    if robek := whole.get("robek"):
        used = max(((y, -f["value"]) for (key, y), f in figures.items() if key == "uncovered_overspending" and f["value"] is not None), default=None)
        body += ['<h2 id="robek">ROBEK</h2>',
                 p(f"{escape(name)} {'sto' if robek['listed'] else 'sto ikke'} i ROBEK {day(robek['as_of'])}. ROBEK er statens register over kommuner med økonomi i ubalanse. Staten kontrollerer budsjettet deres og må godkjenne nye lån (kommuneloven § 28-3). "
                   "Kommuner kan ha kommet til eller gått ut siden."),
                 p(f"Merforbruk som ikke var dekket inn i {used[0]}: {number(max(0, used[1]))} prosent av brutto driftsinntekter (", ssb_table(pages, "12143", ", kommunen med foretakene sine"), ").") if used else "",
                 p("Kilde: ", pages.web(robek["register_url"], "Kommunal- og distriktsdepartementets liste"), ", lest fra ", pages.web(robek["read_from_url"], f"kopien hos {robek['read_from']}"), f" {day(robek['read_on'])}.")]
    if grants := whole.get("state_grants"):
        body += _state_grants(pages, grants, name)
    residents = {(r["group_id"], r["series"], r["year"]): r["residents"] for r in whole["population"]}
    groups = sorted({g for g, _, _ in residents}, key=lambda g: (g != "group:age:all", int((re.search(r"\d+", g) or [0])[0])))
    today, ahead = sorted({y for _, s, y in residents if s == "registered"}), sorted({y for _, s, y in residents if s == "MMMM"})
    if groups:
        def cell(group: str, year: str) -> str:
            low, high = (residents.get((group, s, year)) for s in ("LLML", "HHMH"))
            return number(residents.get((group, "MMMM", year))) + (f" ({number(low)} til {number(high)})" if low is not None and high is not None else "")
        body += ['<h2 id="innbyggere">Innbyggerne</h2>',
                 table("Innbyggere: registrert, og SSBs framskriving i hovedalternativet med lavt og høyt alternativ i parentes", ["Alder", *(f"{y}, registrert" for y in today), *ahead], source=ssb_table(pages, "14746"), rows=
                       [["Alle" if g == "group:age:all" else group_words(g), *(number(residents.get((g, "registered", y))) for y in today), *(cell(g, y) for y in ahead)] for g in groups])]
    return body


def _kommuner(pages: _Pages, areas: list[dict[str, Any]], figures: dict[str, list[dict[str, Any]]]) -> None:
    lines = [(area, line) for area in areas for line in area["cost_lines"]]
    forecasts = pages.data("service_area_forecasts.json", {})
    names = {row["region_code"]: row["region_name"] for rows in figures.values() for row in rows}
    of = {(cost, row["region_code"]): row for cost, rows in figures.items() for row in rows}
    in_order = sorted(names, key=lambda code: (names[code].lower(), code))
    production = {s["id"]: s for s in pages.data("service_production.json", [])}
    wholes = {code: pages.data(f"kommune/{code}.json", {}) for code in in_order}  # empty in a build without the kommuner's own figures
    briefed = [code for code in in_order if wholes[code].get("brief")]
    pages.write("kommuner.html", "Kommuner", [
        p(f"{number(len(names))} kommuner med regnskapstall fra SSB. Hver side viser hva kommunen brukte på {number(len(lines))} tjenester, brukerne, og SSBs framskriving av innbyggerne."),
        p("Tjenestene er de samme for alle kommuner, og står i ", pages.to("kommuner.html", "tjenester.html", "listen over tjenester"), "."),
        p(pages.to("kommuner.html", "drift.html", "Hva det koster å drive tjenestene"), " i hele landet, uten det som betales ut.") if production else "",
        p(f"KI har skrevet en oppsummering {DRAFT} for {number(len(briefed))} av kommunene: hva som skjer, hva de må ta stilling til, og alternativer. De er merket i listen.") if briefed else "",
        ul(pages.to("kommuner.html", f"kommune/{code}.html", names[code]) + f" ({code})" + (", med oppsummering fra KI" if code in briefed else "") for code in in_order)], ["service_area_kommuner"], "kommune/alle", ["service_areas.json"])
    for code in in_order:
        here, short, blocks = f"kommune/{code}.html", [], []
        for area, line in lines:
            k = of.get((line["id"], code))
            blocks.append(f'<h2 id="{slug(line["id"])}">{escape(line["label"])}</h2>')
            blocks.append(p("Tjenesteområde: ", pages.to(here, f"tjenesteomrade/{slug(area['id'])}.html", area["label"]), ". ",
                            pages.to(here, f"kostnad/{slug(line['id'])}.html", "Alle kommuner i samme tabell"), "."))
            if not k:
                blocks.append(p("SSB har ikke tall for kommunen her."))
                continue
            group, note = group_words(line["group_id"]), _planning_note(area, line)
            rows = [("Netto driftsutgifter, 1000 kr", k["net"]), ("Andel av kommunens netto driftsutgifter, prosent", k["net_share_of_kommune_net_pct"]), ("Brutto driftsutgifter, 1000 kr", k["gross"]),
                    ("Egen produksjon, 1000 kr", k["own_production"]), ("Kjøp av tjenester fra andre, 1000 kr", k["purchased_production"]), ("Overføringer, 1000 kr", k["transfers"]),
                    *([("Ikke fordelt på delene over, 1000 kr", k["not_in_the_split"])] if k["not_in_the_split"] else []),
                    ("Brukerbetaling (inntekt), 1000 kr", k["user_fees"]), ("Driftsinntekter i alt, 1000 kr", k["operating_income"]),
                    (f"Brukere{' (' + line['users_label'] + ', ' + line['users_year'] + ')' if line['users_label'] else ''}", k["users"]), ("Netto per bruker, kr", k["net_kroner_per_user"])]
            if line["group_id"]:
                rows += [(f"Innbyggere {group}, {line['residents_year']}", k["residents"]), ("Netto per innbygger i gruppen, kr", k["net_kroner_per_resident"])]
            blocks.append(table(f"{names[code]}: {line['label']}, regnskap {line['year']} (SSB KOSTRA)", ["Hva", "Tall"], [[escape(w), number(v)] for w, v in rows]))
            blocks.append(p(escape(note)) if note else "")
            said = f"{line['label']}: netto {number(k['net'])} tusen kr i {line['year']}"
            by: dict[str, dict[str, list[Any]]] = defaultdict(dict)
            for alternative, year, residents, net, change in forecasts.get(line["id"], {}).get(code, []):
                by[str(year)][alternative] = [residents, net, change]
            years = [y for y in sorted(by) if "MMMM" in by[y]]
            if years and k["residents"]:
                def cell(year: str, alternative: str, n: int) -> str:
                    return number(by[year][alternative][n]) if alternative in by[year] else "ikke oppgitt"
                blocks.append(table(f"Framskriving, innbyggere {group}. Kronene er prosjektets utregning, ikke en budsjettprognose: innbyggere ganget med beløpet per innbygger i {line['year']}.",
                                    ["År", "Innbyggere, hovedalternativet", "Lav", "Høy", "Netto ved uendret beløp per innbygger, 1000 kr", "Lav", "Høy", f"Endring mot {line['year']}, 1000 kr"],
                                    [[y, cell(y, "MMMM", 0), cell(y, "LLML", 0), cell(y, "HHMH", 0), cell(y, "MMMM", 1), cell(y, "LLML", 1), cell(y, "HHMH", 1), cell(y, "MMMM", 2)] for y in years]))
                said += f". SSB venter {number(by[years[-1]]['MMMM'][0])} innbyggere {group} i {years[-1]} (hovedalternativet), mot {number(k['residents'])} i {line['residents_year']}"
                if note:
                    said += f". {group} er prosjektets valg av planleggingsgruppe, ikke en aldersgrense i loven"
            else:
                blocks.append(p("Ingen framskriving for denne linjen."))
            short.append(escape(said + "."))
        whole = wholes[code]
        own = pages.data(f"service_production/{code[:2]}.json", {}).get(code) if production else None
        if own:
            blocks += ['<h2 id="drift">Hva det koster å drive tjenestene ' + DRAFT + "</h2>", p("Drift og det som er betalt ut, hver for seg. Et lavt tall betyr ikke at tjenesten er god. ", pages.to(here, "drift.html", "Hva tallene omfatter"), "."),
                       table(f"{names[code]}, regnskap (SSB KOSTRA) {DRAFT}", PRODUCTION_HEADS, [_production_row(production[x["production_id"]], x) for x in own["lines"]])]
        pages.write(here, f"{names[code]}: tjenester, kostnad og framskriving", [
            *(_brief(pages, whole["brief"], names[code]) if whole.get("brief") else [p("KI har ikke skrevet noen oppsummering for denne kommunen.")] if briefed else []),
            "<h2>Tjenestene kort</h2>", ul(short),
            p("<strong>Tallene sier ikke hva loven krever.</strong> Regnskapet viser hva kommunen brukte, ikke det laveste nivået loven tillater. Et lavere tall er ikke en innsparing noen har funnet."),
            p("Hva kommunen skal yte etter loven: ", pages.to(here, "tjenester.html", "listen over tjenester"), f" {DRAFT}. Hva den skal rapportere: ", pages.to(here, "rapportering.html", "rapporteringsplikter"), "."),
            *(p(f'<a href="{escape(own["url"])}">Politiske møter og sakspapirer i {escape(names[code])}</a>, på kommunens egne nettsider eller i systemet den bruker. Lenken er funnet av et program {own["read_on"]} {DRAFT}.')
              for own in whole.get("own_sources", []) if own["kind"] == "meetings"),
            *([p(f"Vi har ikke funnet hvor {escape(names[code])} legger ut møteplan og sakspapirer. Det betyr ikke at de mangler.")]
              if whole and not any(own["kind"] == "meetings" for own in whole.get("own_sources", [])) else []),
            *_meetings(whole or {}, names[code]),
            *(_economy_and_residents(pages, whole, names[code]) if whole else []),
            *_preparedness(pages, here, whole.get("outlook") or [], names[code]),
            *_climate(pages, here, whole.get("outlook") or [], names[code]),
            *_health(whole.get("outlook") or [], names[code]),
            *blocks], ["service_area_kommune", *(["kommune"] if whole else []), *(["service_production_kommune"] if own else [])], f"kommune/{code}", ["service_areas.json", "service_area_forecasts.json", *([f"kommune/{code}.json"] if whole else []), *([f"service_production/{code[:2]}.json"] if own else [])])
    for area, line in lines:
        here, rows = f"kostnad/{slug(line['id'])}.html", sorted(figures.get(line["id"], []), key=lambda r: (r["region_name"].lower(), r["region_code"]))
        note = _planning_note(area, line)
        pages.write(here, f"{line['label']}, kommune for kommune", [
            p("Tjenesteområde: ", pages.to(here, f"tjenesteomrade/{slug(area['id'])}.html", area["label"]), ". Rekkefølgen er alfabetisk og sier ingenting om kommunene."), p(escape(note)) if note else "",
            table(f"Regnskap {line['year']} (SSB KOSTRA)", ["Kommune", "Netto, 1000 kr", "Andel av netto driftsutgifter, prosent", "Brukere", "Netto per bruker, kr", "Netto per innbygger i gruppen, kr"],
                  [[pages.to(here, f"kommune/{r['region_code']}.html", r["region_name"]), *(number(r[f]) for f in ("net", "net_share_of_kommune_net_pct", "users", "net_kroner_per_user", "net_kroner_per_resident"))] for r in rows])],
            ["service_area_kommuner"], f"service-area/{quote(area['id'], safe='')}", ["service_areas.json"])


def ministry_file(name: str) -> str:
    """The page of a ministry. share.js plainAddress makes the same name."""
    return f"departement/{body_slug(name)}.html"


def body_slug(name: str) -> str:
    """The name of a public body as part of an address. share.js faultSlug makes the same."""
    return re.sub(r"[^a-z]+", "-", name.lower().translate(str.maketrans({"æ": "ae", "ø": "o", "å": "a"})))


def _money(value: int) -> str:
    return number(round(value / 1e6))


def _quoted(passage: dict[str, Any]) -> str:
    return escape(passage["text"]) + (ul(map(escape, passage["items"])) if passage["items"] else "")


def _overall(o: dict[str, Any] | None) -> list[str]:
    """The audit's overall grade, as ministry.js says it (issue #709): under its own name, with the sentence that names the ministry responsible."""
    if not o:
        return []
    return [p(f"Riksrevisjonens samlede vurdering av undersøkelsen: {escape(o['grade'])}"), ul(map(_quoted, o["passages"])) if o["passages"] else "",
            "" if any(o["responsible"] in x["text"] for x in o["passages"]) else p(f"Om ansvaret står det: «{escape(o['responsible'])}»")]


def _ministry(pages: _Pages, here: str, name: str, m: dict[str, Any]) -> list[str]:
    """One ministry as ministry.js shows it: the AI summary, Riksrevisjonen's findings, whom the services are for, the budget and the staff."""
    body = _brief(pages, m["brief"], name, "departementet", "tall fra denne siden") if m["brief"] else [p("KI-oppsummeringen er ikke med denne gangen. Den vises bare når alle tallene den bygger på, er hentet og uendret.")]

    def missing(id_: str, title: str, what: str, href: str, words: str) -> list[str]:
        """A part the build could not fetch, as ministry.js says it: never as zero or none."""
        return [f'<h2 id="{id_}">{title}</h2>', p(f"Vi fikk ikke hentet {what} da siden ble bygget. Det betyr ikke at det ikke finnes. ", pages.web(href, words), ".")]
    if m["audits"] is None:
        body += missing("riksrevisjonen", "Hva Riksrevisjonen mener bør bli bedre", "rapportene fra Riksrevisjonen", "https://www.riksrevisjonen.no/rapporter/", "Se rapportene hos Riksrevisjonen")
    else:
        body += ['<h2 id="riksrevisjonen">Hva Riksrevisjonen mener bør bli bedre</h2>',
                 p("Sitatene er hentet ordrett fra innstillingene, der Stortingets kontroll- og konstitusjonskomité gjengir rapportene. Hva departementet har gjort etterpå, står ikke her.") if m["audits"]
                 else p("Vi har ikke funnet noen rapport som retter kritikk eller råd til dette departementet, blant dem Stortinget har behandlet siden høsten 2023.")]
        for r in m["audits"]:
            body += [f"<h3>{escape(r['title'])}</h3>",
                     p(f"Dokument 3:{r['number']} ({escape(r['session'])}). ", pages.web(r["recommendation_url"], "Stortingets behandling"), ", ", pages.web(r["document_url"], "hele rapporten"), "."),
                     *_overall(r["overall"]),
                     (p("Dette fant Riksrevisjonen:") + ul(map(escape, r["conclusions"]))) if r["conclusions"] else "",
                     (p("Slik gjengir kontrollkomiteen kritikken:") + ul(map(_quoted, r["graded_sentences"]))) if r["graded_sentences"] else "",
                     (p("Kritikk i rapporten som ikke navngir dette departementet:") + ul(map(_quoted, r["other_graded_sentences"]))) if r["other_graded_sentences"] else "",
                     (p("Dette anbefaler Riksrevisjonen:") + ul(escape(x["text"]) for x in r["advice"])) if r["advice"] else ""]
    if m["lines"] is None:
        body += missing("brukere", "Hvem tjenestene er for, og hva som kommer", "tallene på brukere og innbyggere", "https://www.ssb.no/", "Se tallene hos SSB")
    elif m["lines"]:
        body += ['<h2 id="brukere">Hvem tjenestene er for, og hva som kommer</h2>',
                 p("Tallene er eksempler vi har valgt. Tallene framover er et regnestykke der like stor del av hver aldersgruppe bruker tjenesten som i dag. De er ikke en prognose.")]
        for r in m["lines"]:
            how, cost = "SSBs framskriving" if r["kind"] == "right" else "regnestykke", r["cost"]
            unit, ahead = "" if r["unit"] == "personer" else f" {r['unit']}", {x["year"]: x["value"] for x in r["ahead"] or [] if x["alternative"] == "MMM"}
            years = {**{y: number(v) for y, v in sorted(r["years"].items())[-5:]}, **{f"{y}, {how}": number(v) for y, v in sorted(ahead.items())}}
            body += [f"<h3>{escape(r['title'])}</h3>", p(f"{number(r['value'])}{escape(unit)} {escape(r['means'])}, {escape(r['year'])}. Kilde: ", pages.web(r["url"], f"SSB, tabell {r['table']}"), "."),
                     table(r["title"] + (f" ({r['unit']})" if unit else ""), ["År", "Tall"], [[escape(y), v] for y, v in years.items()]),
                     p(f"Budsjettet for {cost['year']} har {_money(cost['amount'])} millioner kroner til dette (kapittel {int(cost['chapter'])}). Det er {number(cost['each'])} kroner for hver, i snitt.") if cost else ""]
    if m["budget"]:
        b = m["budget"]
        body += [f'<h2 id="budsjett">Statsbudsjettet for {b["year"]}</h2>',
                 p(f"{_money(b['now'])} millioner kroner er vedtatt for {b['year']}, mot {_money(b['before'])} millioner i budsjettet for {b['year_before']}. Lån, kapital og overføringen til oljefondet er ikke med."),
                 table("Kapitlene i millioner kroner, ikke justert for prisvekst", ["Kapittel", str(b["year_before"]), str(b["year"])],
                       [[pages.web(c["url"], f"{int(c['chapter'])} {c['chapter_title']}"), _money(c["before"]), _money(c["now"])] for c in b["chapters"]])]
    else:
        body += missing("budsjett", "Statsbudsjettet", "statsbudsjettet", "https://statsregnskapet.dfo.no/", "Se bevilgningene hos DFØ")
    if not m["staff"]:
        body += missing("ansatte", "Hvor mange som arbeider der", "tallet på årsverk", "https://www.ssb.no/statbank/table/12623", "Se tallene hos SSB")
    else:
        s = m["staff"]
        body += ['<h2 id="ansatte">Hvor mange som arbeider der</h2>', table("Avtalte årsverk i departementet og virksomhetene under det", ["År", "Årsverk"], [[y, number(v)] for y, v in sorted(s["fte"].items())], ssb_table(pages, str(s["table"])))]
    return body


def _ministry_hearings(pages: _Pages, name: str) -> list[str]:
    """The hearings ministry.js shows on the ministry's page. A plain page has no clock, so it lists the deadlines from the day of the law data on and says that day."""
    title, held = '<h2 id="horinger">Høringer</h2>', pages.data("hearings.json", {})
    source = "https://www.regjeringen.no/no/dokument/hoyringar/id1763/"
    if not held:
        return [title, p("Vi fikk ikke hentet høringene da siden ble bygget. Det betyr ikke at det ikke finnes. ", pages.web(source, "Se dem hos regjeringen.no"), ".")]
    since, sent = str((pages.build["build"].get("law_data_as_of") or {}).get("laws") or "")[:10], held["ministry_consultations"]
    mine = {d[0] for d in pages.data("documents.json") if name in (d[12] or [])}

    def end(h: dict[str, Any]) -> str:
        return h.get("deadline") or h.get("input_deadline") or h.get("start") or ""

    def line(h: dict[str, Any]) -> str:
        who = h["committee"] if "cases" in h else h["ministry"]
        what = "Frist" if "cases" not in h or h["input_deadline"] else "Holdes"
        return f"{what} {day(end(h))}: " + pages.web(h["url"], h["cases"][0]["title"] if "cases" in h else h["title"]) + (f" ({escape(who)})" if who else "")
    coming = sorted((h for h in [*held["storting_hearings"], *(sent or [])] if end(h)[:10] >= since and end(h) and not h.get("cancelled")), key=end)
    own = [h for h in coming if h.get("ministry") == name]
    others = [h for h in coming if h.get("ministry") != name and any(law["document_id"] in mine for law in h["laws"])]
    dated, saved = any(c["deadline"] for c in sent or []), max((c["list_saved"] for c in sent or [] if c["list_saved"]), default=None)
    return [title, p(f"Her står høringer med frist {day(since)} eller senere. Noen av fristene kan ha gått ut når du leser dette."),
            *([p("Sendt ut av departementet:") + ul(map(line, own)) if own else p("Vi fant ingen fra dette departementet.")] if dated else []),
            p("Høringer som nevner en lov der Lovdata oppgir dette departementet. Et program har funnet lovens navn i tittelen eller omtalen, og det kan ta feil. [Ikke validert]") + ul(map(line, others)) if others
            else p("Vi fant ingen " + ("andre " if dated else "") + "høringer som nevner en lov der Lovdata oppgir dette departementet."),
            p("Høringene fra departementene er fra ", pages.web(source, "listen hos regjeringen.no"), f", lagret {day(saved)}. Nye høringer og endrede frister etter den dagen er ikke med.") if saved
            else "" if dated else p("Fristene for høringene fra departementene er ikke i dataene våre. ", pages.web(source, "Se dem hos regjeringen.no"), ".")]


def _ministries(pages: _Pages) -> None:
    listing, held = "departementer.html", pages.data("ministries.json", {})
    rows, files = sorted(held.get("rows", []), key=lambda r: r["ministry"].lower()), {f["ministry"]: f["file"] for f in held.get("files", [])}
    if not rows:
        pages.write(listing, "Departementer", [p("Dette bygget har ingen departementer.")], [])
        return

    def said(r: dict[str, Any]) -> str:
        name, head = r["ministry"], (r.get("short") or {}).get("headline")
        words = pages.to(listing, ministry_file(name), name) if name in files else escape(name)
        return words + f": {number(r['laws'])} lover og {number(r['regulations'])} forskrifter" + (f". [{KI_STATEMENTS[head['kind']]}] {escape(head['text'])} ({escape(head['mark'])})" if head else "")
    pages.write(listing, "Departementer", [
        p("Hvert departement med statsbudsjettet, hvem tjenestene er for, hva Riksrevisjonen har funnet, og ideer til forbedring.") if files else p("Vi fikk ikke hentet budsjettet, brukertallene, årsverkene eller rapportene fra Riksrevisjonen da siden ble bygget."), ul(map(said, rows))], ["ministries"], "departementer", ["ministries.json"])
    for name, file in files.items():
        here = ministry_file(name)
        heard = [f for f in ("hearings.json",) if (pages.out / "data" / f).is_file()]
        pages.write(here, name, _ministry(pages, here, name, pages.data(file)) + _ministry_hearings(pages, name), ["ministries", *(["hearings"] if heard else [])],
                    f"departementer/{quote(name, safe='')}", [file, *heard])


def _service_areas(pages: _Pages, areas: list[dict[str, Any]]) -> None:
    listing = "tjenesteomrader.html"
    pages.write(listing, "Tjenesteområder: brukere og kostnad", [
        p(f"{number(len(areas))} områder. Koblingen fra lov til område er prosjektets egen {DRAFT}; tallene er SSBs og gjelder hele området, ikke en paragraf."),
        ul(pages.to(listing, f"tjenesteomrade/{slug(x['id'])}.html", x["label"]) for x in areas)], ["service_areas"], "service-areas", ["service_areas.json"])
    for area in areas:
        here = f"tjenesteomrade/{slug(area['id'])}.html"
        body = [p(f"Ytes av {LEVEL.get(area['level'], escape(area['level']))}."), f"<h2>Hva tjenesten er {DRAFT}</h2>",
                p(f"Skrevet av KI ({ai_wrote(area['service_types'])}) ut fra lovteksten.") if area["service_types"] else "",
                ul(pages.to(here, f"tjeneste/{slug(t['id'])}.html", t["label"]) + (f": {escape(t['recipients'])}" if t["recipients"] else "") for t in area["service_types"]) if area["service_types"] else p("Prosjektet har ikke skrevet ned noen tjeneste i området."),
                f"<h2>Paragrafene området er koblet til {DRAFT}</h2>",
                ul(pages.section(here, s["section_id"], _basis_name(s)) + ": " + escape(", ".join([ROLE.get(r, r) for r in s["roles"]] + (["aldersgruppen er satt mot den"] if s["area_link"] else []))) for s in area["sections"]),
                "<h2>Hva kommunene brukte</h2>"]
        for line in area["cost_lines"]:
            rows = [("Netto driftsutgifter, 1000 kr", line["net"]), ("Brutto driftsutgifter, 1000 kr", line["gross"]), ("Kommuner med tall", line["kommuner"]),
                    (f"Brukere ({line['users_label']}, {line['users_year']})" if line["users_label"] else "Brukere", line["users"]), ("Netto per bruker, kr", line["net_kroner_per_user"])]
            if line["group_id"]:
                rows += [(f"Innbyggere {group_words(line['group_id'])}, {line['residents_year']}", line["residents"]), ("Netto per innbygger i gruppen, kr", line["net_kroner_per_resident"])]
            note = _planning_note(area, line)
            body += [table(f"{line['label']}, regnskap {line['year']}, kommunene lagt sammen", ["Hva", "Tall"], [[escape(w), number(v)] for w, v in rows]), p(escape(note)) if note else "",
                     p(pages.to(here, f"kostnad/{slug(line['id'])}.html", f"{line['label']}, kommune for kommune"))]
        if not area["cost_lines"]:
            body.append(p("Prosjektet har ingen regnskapstall for dette området."))
        pages.write(here, area["label"], body, ["service_area"], f"service-area/{quote(area['id'], safe='')}", ["service_areas.json"])


CHECKLIST_SERVICES = ("service_type:byggesaksbehandling", "service_type:forhaandskonferanse-i-byggesak")  # the same two as in checklists.js


def _checklists(pages: _Pages, here: str) -> list[str]:
    """DiBK's checklists for building permits, briefly: each point by theme with its legal basis, and what a language model asks about it."""
    points = pages.data("building_checklists.json", {"points": []})["points"]
    if not points:
        return []
    themes: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for x in points:
        themes[x["theme"] or "Uten tema"].append(x)
    asked = [(x, d) for x in points for d in x["doubts"]]
    where = lambda s: pages.section(here, s["section_id"], _basis_name(s))  # noqa: E731
    body = ["<h2>Sjekklister for byggesak</h2>", p(f"{number(len(points))} punkter fra ", pages.web(DIBK_LISTS, "DiBKs nasjonale sjekklister"), ", ord for ord. Der en annen enn DiBK eier punktet, står det ved punktet.")]
    if asked:
        body += ["<h3>Hjemler KI stiller spørsmål ved</h3>", p(f"Analyse fra KI ({ai_wrote([dict(d, drafted=d['written_on']) for _, d in asked])}). {DRAFT} KI mener at stedet ser ut til å handle om noe annet enn det punktet spør om."),
                 ul(f"{escape(x['number'])} {escape(x['name'])} {'En av hjemlene' if len(x['basis']) > 1 else 'Hjemmelen'} er: {escape(d['basis_as_written'])}. KI mener: {escape(d['why_nb'])} I {where(d['section'])} står det: «{escape(d['quote'])}» "
                    + (f"KI foreslår: {escape(d['should_be'])}." if d["should_be"] else "KI har ikke funnet et sted som passer bedre.") for x, d in asked)]
    for theme, own in themes.items():
        body += [f"<h3>{escape(theme)}</h3>", ul(f"{escape(x['number'])} {escape(x['name'])}" + (f" (punkt fra {escape(x['owner_name'])})" if x["owner_name"] != "DiBK" else "")
                 + (f" Hjemmel: {escape('; '.join(b['as_written'] for b in x['basis']))}." if x["basis"] else "") for x in own)]
    return body


def _service_types(pages: _Pages, areas: list[dict[str, Any]]) -> None:
    types, listing, area_label = pages.data("service_types.json", []), "tjenester.html", {x["id"]: x["label"] for x in areas}
    texts: dict[str, dict[str, Any]] = {}
    for document in sorted({b["document_id"] for t in types for b in t["legal_basis"] if b["section_id"]}):
        texts.update((s["id"], s) for s in pages.data(f"doc/{document.replace(':', '-')}.json")["sections"])
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for t in types:
        groups[area_label.get(t["service_area_id"], "Andre tjenester")].append(t)
    body = [p(f"{number(len(types))} tjenester som kommuner og fylkeskommuner yter. KI ({ai_wrote(types)}) har skrevet listen ut fra lovteksten. Den er et utkast {DRAFT} og er ikke fullstendig.")]
    for label in sorted(groups, key=lambda g: (g == "Andre tjenester", g)):
        body += [f"<h2>{escape(label)}</h2>", ul(pages.to(listing, f"tjeneste/{slug(t['id'])}.html", t["label"]) + f" (ytes av {LEVEL.get(t['level'], escape(t['level']))})" for t in groups[label])]
    pages.write(listing, "Tjenester med lovhjemler", body, ["service_types"], "service-types", ["service_types.json"])
    for t in types:
        here = f"tjeneste/{slug(t['id'])}.html"
        body = [p(f"Utkast skrevet av KI ({ai_wrote([t])}). {DRAFT}"),
                p(f"Ytes av {LEVEL.get(t['level'], escape(t['level']))}. ", f"For: {escape(t['recipients'])}." if t["recipients"] else "Hvem den gjelder, er ikke skrevet ned.")]
        if t["service_area_id"] in area_label:
            body.append(p("Kostnad og brukere: ", pages.to(here, f"tjenesteomrade/{slug(t['service_area_id'])}.html", area_label[t["service_area_id"]]), "."))
        body.append("<h2>Paragrafene tjenesten bygger på, med lovens egen tekst</h2>")
        for b in t["legal_basis"]:
            body.append(f"<h3>{pages.section(here, b['section_id'], _basis_name(b)) if b['in_build'] else escape(b['ref']) + ' (finnes ikke i dataene våre)'}</h3>")
            body.append(p(f"KI mener at paragrafen sier noe om dette: {escape(ROLE.get(b['role'], b['role']))}. {DRAFT}"))
            if b["section_id"] in texts:
                body.append("<blockquote>" + "".join(p(escape(x)) for x in (texts[b["section_id"]]["text"] or "").splitlines() if x.strip()) + "</blockquote>")
        if t["id"] in CHECKLIST_SERVICES:
            body += _checklists(pages, here)
        if t["registered_services"]:
            body += ["<h2>Registrert av kommuner i Felles datakatalog</h2>", p(f"At de hører til denne tjenesten, er vårt forslag. {DRAFT}"),
                     ul(pages.web(r["catalogue_page"], r["title"]) + f", {escape(r['authority_name'] or 'uten navn på organet')}" for r in t["registered_services"])]
        pages.write(here, t["label"], body, ["service_type", "section", *(["building_checklists"] if t["id"] in CHECKLIST_SERVICES else [])], f"service-type/{quote(t['id'], safe='')}", ["service_types.json"])


def _lovlab(pages: _Pages, areas: list[dict[str, Any]], counted: dict[str, dict[str, int]]) -> None:
    here, rows, seen = "lovlab.html", [], set()
    for area in areas:
        for s in area["sections"] if area["cost_lines"] else []:
            if s["section_id"] in seen or s["section_id"] not in counted:
                continue
            seen.add(s["section_id"])
            on = [x for x in areas if any(y["section_id"] == s["section_id"] for y in x["sections"])]
            c = counted[s["section_id"]]
            rows.append([pages.section(here, s["section_id"], _basis_name(s)), number(c["under"]), number(c["refers"]), number(c["forms"]),
                         "<br>".join(pages.to(here, f"tjenesteomrade/{slug(x['id'])}.html", x["label"]) + "".join(f"<br>{escape(line['label'])}: netto {number(line['net'])} tusen kr i {line['year']}" for line in x["cost_lines"]) for x in on)])
    pages.write(here, "Lovlab: hva berøres hvis en paragraf endres eller oppheves?", [
        p("Lovlab viser det som er koblet til en paragraf i dataene: forskrifter, henvisninger, skjemaer, tjenester, brukere og kostnad. Den regner ikke ut hva en lovendring vil bety, og den foreslår ingen endring. Den viser hva noen må se på."),
        "<h2>Prøvebenken i portalen</h2>",
        p("I portalen, i en nettleser, kan leseren skrive en endring i paragrafen, ledd for ledd. Laben viser da hvilke koblinger som ikke stemmer lenger, for eksempel en forskrift som viser til et ledd som er borte eller har fått et nytt nummer, og hvilke noen må lese. "
          "Leseren vurderer hver av dem, og kan sammenligne flere forsøk. Leseren kan også kopiere en pakke til sin egen KI og lime svaret inn. Laben tar bare inn funn med et sitat som står ord for ord i kilden, og merker dem som ikke validert. Portalen sender ingenting til noen KI."),
        "<h2>Regnestykket</h2>",
        p("I portalen setter leseren inn sin egen prosent. Laben regner bare dette: endring i kroner i året = netto driftsutgifter × prosenten / 100. "
          "Tallet for landet står i tabellen under, og tallet for én kommune på kommunens side. Er netto null eller negativt, regner laben ikke."),
        p("Prosenten er leserens egen forutsetning. Dataene sier ikke om en endring i paragrafen endrer kostnaden, eller med hvor mye. Tallene gjelder hele tjenesteområdet, ikke paragrafen, og et lavere tall er ikke en innsparing noen har funnet."),
        "<h2>Paragrafene som har regnskapstall</h2>", p(f"Koblingen fra paragraf til tjenesteområde er prosjektets egen. {DRAFT}"),
        table("Det som er koblet til hver paragraf", ["Paragraf", "Forskrifter gitt med hjemmel her", "Bestemmelser som viser hit", "Skjemaer", "Tjenesteområde og hele områdets kostnad for landet"], rows),
        p("For en annen paragraf: finn loven i ", pages.to(here, "lover.html", "listen over lover"), ". Under hver paragraf står det som er koblet til den."),
        p("Ikke med på denne siden: rundskriv, rettsavgjørelser, forarbeider, statens utgifter, og hva endringen selv går ut på.")], ["references", "service_areas"], "lab", ["service_areas.json"])


def _storting(pages: _Pages) -> None:
    whole, listing = pages.data("law_decisions.json", {"decisions": [], "sessions_read": []}), "stortinget.html"
    items = []
    for d in whole["decisions"]:
        here = f"lovvedtak/{slug(d['law_decision_id'])}.html"
        name = next((x["title"] for x in d["acts"] if x["title"]), None) or next((c["title"] for c in d["cases"] if c["title"]), d["law_decision_id"])
        items.append(pages.to(listing, here, name) + f" ({escape(d['law_decision_id'])}, {escape(d['session'])})")
        body = [p(pages.web(d["law_decision_url"], "Lovvedtaket hos Stortinget"), ".")]
        for act in d["acts"]:
            words = act["short_title"] or act["title"] or act["act_id"]
            body.append(p("Loven: ", pages.to(here, pages.document_page[act["act_id"]], words) if act["act_id"] in pages.document_page else escape(words) + " (finnes ikke i dataene våre)",
                          *(f". {label}: {escape(act[key])}" for label, key in (("Forslag", "proposal"), ("Fra", "proposed_by"), ("Innstilling", "recommendation")) if act.get(key)), "."))
        for case in d["cases"]:
            body += [f"<h2>{escape(case['title'] or 'Saken')}</h2>", p(escape(case["summary"])) if case["summary"] else "", p(pages.web(case["url"], "Saken hos Stortinget"), "."),
                     ul(pages.web(x["url"], x["text"] or x["kind"]) for x in case["documents"]) if case["documents"] else "",
                     table("Behandlingen", ["Dato", "Trinn"], [[day(e["date"]), escape(e["step"] or e["code"])] for e in case["events"]]) if case["events"] else ""]
            if case["vote_list"]:
                body.append(table("Voteringer. Der Stortinget ikke oppgir stemmetall, står det «ikke oppgitt».", ["Dato", "Hva det ble stemt over", "Vedtatt", "For", "Mot"],
                                  [[day(v["time"]), escape(v["topic"] or ""), {True: "ja", False: "nei"}.get(v["adopted"], "ikke oppgitt"), number(v["votes_for"]), number(v["votes_against"])] for v in case["vote_list"]]))
        pages.write(here, name, body, ["law_decision"], f"law-decision/{quote(d['law_decision_id'], safe='')}", ["law_decisions.json"])
    pages.write(listing, "Lovvedtak i Stortinget", [p(f"{number(len(items))} lovvedtak fra sesjonene {escape(', '.join(whole['sessions_read']))}, de nyeste først."), ul(items)],
                ["law_decisions"], "law-decisions", ["law_decisions.json"])


def _forms(pages: _Pages) -> None:
    links: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for link in pages.data("form_links.json", []):
        links[link["form_id"]].append(link)
    owners: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for form in pages.data("forms.json", []):
        owners[slug(str(form["owner_organisation_number"] or "uten-etat"))].append(form)
    listing = "skjemaer.html"
    named = sorted(((forms[0]["owner_name"] or "Uten oppgitt etat", key, forms) for key, forms in owners.items()), key=lambda x: (x[0], x[1]))
    pages.write(listing, "Rapporteringsskjemaer etter etat", [p(f"{number(sum(map(len, owners.values())))} skjemaer i Oppgaveregisteret."),
                ul(pages.to(listing, f"skjemaer/{key}.html", name) + f" ({number(len(forms))})" for name, key, forms in named)], ["forms_list"], "forms", ["forms.json", "form_links.json"])
    for name, key, forms in named:
        here, body = f"skjemaer/{key}.html", []
        for form in sorted(forms, key=lambda f: (f["title"] or "", f["id"])):
            bases = [pages.section(here, link["to_id"], f"{doc_name(link['to_document_title'], link['to_document_short_title'])} {section_head(link['section_number'])}") if link["to_kind"] == "section" and link["to_id"]
                     else escape(f"{link['title_as_written'] or ''} {link['reference_as_written'] or ''}".strip()) + " (ikke koblet til en paragraf i dataene våre)" for link in links[form["id"]]]
            body += [f"<h2>{escape(form['title'] or 'Uten tittel')}{' (' + escape(form['number']) + ')' if form['number'] else ''}</h2>", p(escape(form["purpose"])) if form["purpose"] else "",
                     p(pages.web(form["web_address"], "Skjemaets nettside, slik registeret oppgir den"), ".") if form["web_address"] else "",
                     p("Lovhjemler skjemaet oppgir:") + ul(dict.fromkeys(bases)) if bases else p("Registeret oppgir ingen lovhjemmel.")]
        pages.write(here, f"Skjemaer fra {name}", body, ["form"], "forms", ["forms.json", "form_links.json"])


def _duties_and_reporting(pages: _Pages) -> None:
    here, kor = "rapportering.html", pages.data("kor_duties.json", [])
    kor = kor["duties"] if isinstance(kor, dict) else kor
    body = [p(f"{number(len(kor))} rapporteringsplikter staten har lagt på kommuner og fylkeskommuner, slik Kommunalt rapporteringsregister oppgir dem. Minuttene er etatenes egne anslag per innsending.")]
    for d in sorted(kor, key=lambda d: (d["owner_name"] or "", d["title"] or "")):
        bases = [pages.section(here, b["to_id"], f"{doc_name(b['to_document_title'], b['to_document_short_title'])} {section_head(b['section_number'])}") if b["to_kind"] == "section" and b["to_id"]
                 else escape(f"{b['title_as_written'] or ''} {b['reference_as_written'] or ''}".strip()) + " (finnes ikke i dataene våre)" for b in d["legal_basis"]]
        body += [f"<h2>{escape(d['title'] or 'Uten tittel')}</h2>", p(f"Etat: {escape(d['owner_name'] or 'ikke oppgitt')}. Ganger i året: {number(d['times_per_year'])}. Minutter per elektronisk innsending: {number(d['minutes_electronic'])}."),
                 p(escape(d["purpose"])) if d["purpose"] else "", p("Lovhjemmel: ", "; ".join(bases), ".") if bases else ""]
    pages.write(here, "Hva kommuner skal rapportere til staten", body, ["kor_duties"], None, ["kor_duties.json"])
    here, by = "plikter.html", defaultdict(list)
    for d in pages.data("duties.json", []):
        by[d["document_id"]].append(d)
    body = [p(f"Et program har funnet ord som «kommunen skal» i {number(sum(map(len, by.values())))} paragrafer. Hver er en kandidat til plikt {DRAFT}, og programmet finner ikke alle. Setningene står under paragrafen på lovens side.")]
    for prefix, title in (("law:", "Lover"), ("forskrift:", "Forskrifter")):
        found = sorted((x for x in by.values() if x[0]["document_id"].startswith(prefix)), key=lambda x: doc_name(x[0]["document_title"], x[0]["document_short_title"]).lower())
        body += [f"<h2>{title}</h2>", ul(pages.to(here, pages.document_page[x[0]["document_id"]], doc_name(x[0]["document_title"], x[0]["document_short_title"])) + ": "
                                         + ", ".join(pages.section(here, d["section_id"], section_head(d["section_number"])) for d in x) for x in found)]
    pages.write(here, "Kandidater til plikter for kommunen", body, ["duties", "duties_in_regulations"], "duties", ["duties.json"])


def _changes(pages: _Pages) -> None:
    here, rows = "endringer.html", pages.data("changes.json", [])
    pages.write(here, "Sist endrede lover og forskrifter", [
        p(f"De {number(min(CHANGES, len(rows)))} nyeste av {number(len(rows))}. Datoen er dagen endringen gjelder fra, og den kan ligge fram i tid. Hva endringen gikk ut på, står ikke i dataene."),
        table("Nyeste først", ["Gjelder fra", "Lov eller forskrift", "Endret ved"],
              [[day(r["in_force"]), pages.to(here, pages.document_page[r["document_id"]], doc_name(r["title"], r["short_title"])), escape(r["act_href"])] for r in rows[:CHANGES]])],
        ["changes"], "changes", ["changes.json"])


COMING = {"change": "endres", "add": "er ny", "repeal": "oppheves", "heading": "får ny overskrift", "starts": "begynner å gjelde", "starts_in_part": "får flere deler som begynner å gjelde (hodet sier ikke hvilke)",
          "ends": "slutter å gjelde", "amending_act": "endrer andre lover eller forskrifter"}  # coming.js CHANGE


def _coming(pages: _Pages) -> None:
    """What is about to change for a kommune, by date (issue #568). One page: a page for each document would be hundreds of files."""
    here, found = "kommende-endringer.html", pages.data("coming_changes.json", {})
    title = "Regelendringer kommunen bør forberede seg på"
    if not found:  # a build made before the list
        pages.write(here, title, [p("Dette bygget har ingen liste over kommende endringer.")])
        return
    rows, totals = [r for r in found["rows"] if "kommune" in r["levels"]], found["totals"]

    def part(r: dict[str, Any], x: dict[str, Any]) -> str:
        name = " ".join(filter(None, [section_head(x["number"]), x["section_title"]])) if x["section_id"] else x["part"] or "Hele dokumentet"
        return (pages.section(here, x["section_id"], name) if x["section_id"] else escape(name)) + f" {COMING[x['change']]}. Lovdata skriver: «{escape(x['note'])}»"

    def text(t: dict[str, Any]) -> list[str]:
        ways = [f"{escape(w['way'])}. For: {escape(w['for'])} Mot: {escape(w['against'])}" for w in (t["choice"] or {"ways": []})["ways"]]
        return [p(f"<strong>{escape(t['mark'])}</strong> {escape(t['title'])}. {escape(t['what'])}"), *([p("Forslag fra KI, dette bør avklares:"), ul(escape(c) for c in t["clarify"])] if t["clarify"] else []),
                *([p(f"Forslag fra KI, ulike veier. {escape(t['choice']['question'])}"), ul(ways)] if ways else [])]

    body = [p(f"{number(totals['on_kommune'])} av {number(totals['changes'])} endringer berører paragrafer som kan gi kommunen en plikt {DRAFT}. {number(totals['dated_on_kommune'])} av dem har en dato. "
              "Resten av endringene står i datafilen. Ikke med: vedtatte endringer Lovdata ikke har skrevet note om, forslag, lokale forskrifter og rundskriv.")]
    before: Any = ()
    for r in rows:
        if r["date"] != before:
            before = r["date"]
            body.append(f"<h2>{day(r['date']) if r['date'] else 'Vedtatt, men uten dato'}</h2>")
        body.append("<h3>" + pages.to(here, pages.document_page[r["document_id"]], doc_name(r["title"], r["short_title"])) + "</h3>")
        body.append(ul(part(r, x) for x in r["parts"] if x["duty"] and "kommune" in x["duty_levels"]))
        body += text(r["text"]) if r["text"] else []
    if found["patterns"]:
        about = {r["text"]["id"]: r for r in rows if r["text"]}
        body.append("<h2>På tvers av endringene</h2>")
        for t in found["patterns"]:
            rests = [about[b] for b in t["briefs"] if b in about]
            body += [*text(t), p("Bygger på: " + ", ".join(pages.to(here, pages.document_page[r["document_id"]], doc_name(r["title"], r["short_title"])) + (f" ({day(r['date'])})" if r["date"] else "") for r in rests) + ".")]
    pages.write(here, title, body, ["coming_changes"], "kommende-endringer", ["coming_changes.json", "coming_words.json"])


def _cited(row: dict[str, Any]) -> str:
    """The provision a row cites, named as outdated.js does: the document, then the places in Lovdata's addresses."""
    places = list(dict.fromkeys(filter(None, (re.sub(r"^kap(?=[\dIVX])", "kapittel ", re.sub(r"^§\s*", "§ ", " ".join(path.split("/")[2:]))) for path in row["cited_paths"]))))
    act = re.match(r"(lov|forskrift)/(\d{4})-(\d\d)-(\d\d)(?:-(\d+))?", row["cited_paths"][0])
    name = (doc_name(row["cited_document_title"], row["cited_document_short_title"]) if row["cited_document_title"]
            else f"{act[1]} {int(act[4])}. {MONTHS[int(act[3]) - 1]} {act[2]}" + (f" nr. {act[5]}" if act[5] and act[5] != "0" else "") if act else "ukjent")
    return " ".join([name, ", ".join(places[:4]) + (f" og {number(len(places) - 4)} til" if len(places) > 4 else "")]).strip()


def _outdated_row(pages: _Pages, here: str, row: dict[str, Any]) -> str:
    evidence, reason = row["evidence"], escape(OUTDATED_REASON.get(row["kind"], row["kind"])) + ". "
    if evidence is None:
        reason += escape(OUTDATED_NOT_FOUND.get(row["kind"], ""))
    else:
        by = (f"{evidence['act_title']} ({evidence['act_id'].split(':', 1)[1]}) i Norsk Lovtidend" if evidence["from"] == "lovtidend"
              else "Overskriften hos Lovdata" if evidence["from"] == "heading" else "Lovdatas note under bestemmelsen")
        reason += escape(f"{by}: «{evidence['words']}»")
    notes = "".join(escape(f" Lovdata har en fotnote i samme paragraf: «{re.sub(r'^[0-9]+ +', '', note)}»") for note in row["lovdata_footnotes"])
    checks = "".join(f" Kontrollert {day(c['checked_on'])}: {escape(OUTDATED_ANSWER.get(c['answer'], c['answer']))}. " + pages.web(c["source"], "Kilden") + f" sier: «{escape(c['source_says'])}». "
                     + pages.web(c["report"], "Se meldingen") + "." for c in row["checks"])
    disagree = " Kontrollene er uenige." if len({c["answer"] for c in row["checks"]}) > 1 else ""
    return (pages.section(here, row["section_id"], f"{doc_name(row['document_title'], row['document_short_title'])} {section_head(row['section_number'])}")
            + f": Lovdatas lenke går til {escape(_cited(row))}. {DRAFT} Teksten: «{escape(row['words'])}» {reason}{notes}{disagree}{checks} " + pages.portal(here, "outdated-references/" + quote(row["id"], safe=""), "Si hva som er riktig") + ".")


def _outdated(pages: _Pages) -> None:
    """The possible outdated references (issue #559): laws on the first page, regulations on pages of their own so that none grows too long."""
    here, title, rows = "utdaterte-henvisninger.html", "Mulige utdaterte henvisninger", pages.data("outdated_references.json", [])
    if not rows:
        pages.write(here, title, [p("Dette bygget har ingen slike henvisninger.")], ["section"])
        return
    laws, others = ([r for r in rows if (r["document_kind"] == "law") is is_law] for is_law in (True, False))
    parts = [others[n:n + OUTDATED_ROWS] for n in range(0, len(others), OUTDATED_ROWS)]
    names = [f"utdaterte-henvisninger-forskrifter-{n}.html" for n in range(1, len(parts) + 1)]
    says, files = ["outdated_references"], ["outdated_references.json"]
    pages.write(here, title, [
        p(f"Et program har funnet {number(len(rows))} henvisninger til bestemmelser det ikke finner i gjeldende regler: {number(len(laws))} i lover og {number(len(others))} i sentrale forskrifter. "
          "Noen er utdaterte, andre er riktige som de står. Antallet er ikke et antall feil."),
        p(f"{number(sum(bool(r['checks']) for r in rows))} av {number(len(rows))} er kontrollert mot en kilde. Alle kan hjelpe: åpne paragrafen, finn en kilde som viser hva som er riktig, og meld fra med lenken «Si hva som er riktig». "
          "Meldingen må ha en lenke til kilden og si hva den sier. Skjemaet ligger i portalen og trenger en nettleser."),
        "<h2>I forskrifter</h2>\n" + ul(pages.to(here, name, f"Forskrifter, del {n} av {len(parts)}") + f" ({number(len(part))})" for n, (name, part) in enumerate(zip(names, parts), 1)) if parts else "",
        "<h2>I lover</h2>\n" + ul(_outdated_row(pages, here, r) for r in laws) if laws else ""], says, "outdated-references", files)
    for n, (name, part) in enumerate(zip(names, parts), 1):
        pages.write(name, f"{title} i forskrifter, del {n} av {len(parts)}", [
            p("Funnet av et program. En henvisning her er en mulig feil og ikke en påvist feil. ", pages.to(name, here, "Hva listen er, og hvordan du melder fra"), "."),
            ul(_outdated_row(pages, name, r) for r in part)], says, "outdated-references", files)


def _fault(pages: _Pages, here: str, r: dict[str, Any]) -> str:
    """One finding: what the sources say, then what KI reads out of it, then what KI proposes, each named in words."""
    def cited(x: dict[str, Any], words: str) -> str:
        there = pages.section_page.get(x["section_id"] or "")
        return (pages.to(here, there, words) + ", " + pages.web(x["url"], "hos Lovdata")) if there else pages.web(x["url"], words)

    where = f"{r['title']}, {r['place']}" if r["source_kind"] == "other" else f"{r['place']} i {r['title']}"
    against = "".join(f"<br>Passer ikke med {cited(a, (a['place'] + ' i ' if a['place'] else '') + a['title'])}" + (f": «{escape(a['quote'])}»" if a["quote"] else "")
                      + ("" if a["stands"] else " (ordene er endret siden feilen ble funnet)") + "." for a in r["against"])
    note = " " + escape(r["against_note_nb"]) if r["against_note_nb"] else ""
    if r["state"] == "fixed":
        state = f"Rettet. Kilden sa dette {day(r['closed']['on'])}: «{escape(r['closed']['now'])}» " + pages.web(r["closed"]["source"], "Se kilden") + "."
    elif r["state"] == "not_a_fault":
        state = f"Ikke en feil likevel. {escape(r['closed']['why_nb'])} ({day(r['closed']['on'])}) " + pages.web(r["closed"]["source"], "Se kilden") + "."
    elif r["state"] == "text_changed":
        state = f"Ordene står ikke lenger i teksten fra {day(r['held_on'])}. Ingen har lest den nye teksten ennå, så vi vet ikke om feilen er rettet."
    else:
        state = ("Sto i kilden da den sist ble lest, " if r["source_kind"] == "other" else "Står i Lovdatas tekst fra ") + day(r["held_on"]) + "."
    by = f"{r['generated_by']['model']} {r['generated_by']['version']}" + (f", kontrollert av {r['checked_by']['model']} {r['checked_by']['version']}" if r["checked_by"] else "")
    return (f"<strong>{cited(r, where)}</strong> {DRAFT} {FAULT_TYPE[r['type']]}. {FAULT_WEIGHT[r['weight']]}. {FAULT_BASIS[r['basis']]}.<br>Fra kilden: «{escape(r['quote'])}»{against}"
            f"<br>Analyse fra KI: {escape(r['wrong_nb'])}{note} {escape(r['why_nb'])}<br>Forslag fra KI: {escape(r['fix_nb'])}" + (f"<br>Forslag til endringstekst: {escape(r['amendment_nb'])}" if r["amendment_nb"] else "")
            + (f"<br>{escape(r['coming_nb'])}" if r["coming_nb"] else "") + f"<br>{state} Kan rettes av {escape(', '.join(r['responsible']))}. Skrevet av {escape(by)}, {day(r['written_on'])}. "
            + pages.portal(here, "mulige-feil/" + r["id"].removeprefix("rule-fault-"), "Åpne i portalen") + ".")


def _rule_faults(pages: _Pages) -> None:
    """The possible faults in the rules: those that matter most on the first page, and one page for each body that can see to a correction."""
    here, title, rows = "mulige-feil.html", "Feil i lovverket", pages.data("rule_faults.json", [])
    if not rows:
        pages.write(here, title, [p("Dette bygget har ingen slik liste.")], ["section"])
        return
    says, files, still = ["rule_faults"], ["rule_faults.json"], [r for r in rows if r["state"] == "open"]
    first, names = [r for r in still if r["weight"] == 1], sorted({name for r in rows for name in r["responsible"]})
    of = {name: [r for r in rows if name in r["responsible"]] for name in names}
    pages.write(here, title, [
        p(f"<strong>Dette er mulige feil, ikke bekreftede feil.</strong> KI har funnet {number(len(still))} steder der teksten i norske regler ser ut til å være feil eller ikke passer med en annen regel. {number(len(first))} av dem kan gi feil svar til den som følger teksten. "
          "Ingen jurist og ingen av de ansvarlige har kontrollert listen. Det er de som avgjør om noe er feil."),
        "<h2>Hvem kan rette dem</h2>\n" + ul(pages.to(here, f"mulige-feil-{body_slug(name)}.html", name) + f" ({number(len(of[name]))})" for name in names),
        "<h2>De som kan gi feil svar</h2>\n" + ul(_fault(pages, here, r) for r in first) if first else "",
        "<h2>Rettet</h2>\n" + ul(_fault(pages, here, r) for r in rows if r["state"] == "fixed") if any(r["state"] == "fixed" for r in rows) else ""], says, "mulige-feil", files)
    for name in names:
        page = f"mulige-feil-{body_slug(name)}.html"
        pages.write(page, f"Feil i lovverket: {name}", [
            p(f"<strong>Dette er mulige feil, ikke bekreftede feil.</strong> {number(len(of[name]))} funnet av KI i regler og veiledning som {escape(name)} kan se på. En lov må endres av Stortinget, og departementet lager forslaget. ", pages.to(page, here, "Hva listen er, og alle de andre"), "."),
            ul(_fault(pages, page, r) for r in of[name])], says, "mulige-feil/hos/" + quote(name, safe=""), files)


# The way in: the page under les/, what it is called, and what it holds. The front page and les/index.html give the same list.
WAYS_IN = [
    ("kommuner.html", "Kommune", "hva hver kommune brukte på tjenestene, økonomi, innbyggere og SSBs framskriving, og for noen en oppsummering fra KI"),
    ("departementer.html", "Departementer", "statsbudsjettet, hvem tjenestene er for, funn fra Riksrevisjonen og ideer til forbedring, departement for departement"),
    ("tjenester.html", "Tjenester", "tjenester kommunene yter, med lovteksten de bygger på"),
    ("tjenesteomrader.html", "Brukere og kostnad", "tjenesteområdene for hele landet og kommune for kommune"),
    ("lovlab.html", "Lovlab", "hva som er koblet til en paragraf, og regnestykket laben gjør"),
    ("lover.html", "Lover", "gjeldende lover med tekst og det som er koblet til hver paragraf"),
    ("forskrifter.html", "Forskrifter", "sentrale forskrifter med tekst"),
    ("stortinget.html", "Stortinget", "lovvedtak med forslag, behandling og voteringer"),
    ("skjemaer.html", "Skjemaer", "rapporteringsskjemaer med lovhjemlene de oppgir"),
    ("rapportering.html", "Rapportering", "hva kommuner skal rapportere til staten"),
    ("plikter.html", "Plikter", "paragrafer som kan gi kommunen en plikt"),
    ("endringer.html", "Endringer", "lover og forskrifter som sist ble endret"),
    ("kommende-endringer.html", "Kommende endringer", "vedtatte regelendringer som berører mulige kommuneplikter, etter dato"),
    ("mulige-feil.html", "Feil i lovverket", "mulige feil: steder der lover, forskrifter og rundskriv ser ut til å være feil, med forslag til retting for hvert departement"),
    ("utdaterte-henvisninger.html", "Mulige utdaterte henvisninger", "henvisninger et program ikke fant igjen i gjeldende regler, som alle kan kontrollere"),
    ("om-dataene.html", "Om dataene", "kilder, vilkår og forbehold"),
    ("om-prosjektet.html", "Om prosjektet", "hvem som har laget portalen, hvorfor og hvordan"),
    ("slik-er-det-bygget.html", "Slik er det bygget", "delene portalen består av, og hvorfor vi valgte dem"),
]


# How an older address, with nothing before the #, is made into one of a page here. On the front page too, which is all such an address gives a tool.
LEADS_TO = ("For eksempel er <code>#document/law%3A1982-12-17-84</code> siden <code>les/dokument/law-1982-12-17-84.html</code>, "
            "og <code>#kommune/1103</code> er <code>les/kommune/1103.html</code>.")


def _index(pages: _Pages) -> None:
    here = "index.html"
    pages.write(here, "Forvaltningstvilling Norge som vanlige sider", [
        p("Sidene her kan leses uten å kjøre skript, for eksempel av en KI-assistent som henter en adresse. Følg lenkene; ingen adresse må gjettes."),
        ul(pages.to(here, page, name) + f": {what}" for page, name, what in WAYS_IN),
        "<h2>Har du en adresse med # fra portalen?</h2>",
        p(LEADS_TO),
        p("Det som står etter #, lages i nettleseren og kan ikke hentes. Innholdet finnes igjen her:"),
        ul(["<code>#kommune/1103</code> og <code>#service-area-kommune/…/1103</code>: kommunen med nummer 1103 i " + pages.to(here, "kommuner.html", "listen over kommuner"),
            "<code>#departementer/…</code>: departementet i " + pages.to(here, "departementer.html", "listen over departementer"),
            "<code>#service-type/…</code>: " + pages.to(here, "tjenester.html", "tjenester"), "<code>#service-area/…</code>: " + pages.to(here, "tjenesteomrader.html", "brukere og kostnad"),
            "<code>#document/law:2005-06-17-64</code>, <code>#section/…</code> og <code>#lab/…</code>: loven med den datoen og det nummeret i " + pages.to(here, "lover.html", "lover") + " eller " + pages.to(here, "forskrifter.html", "forskrifter"),
            "<code>#law-decision/…</code>: " + pages.to(here, "stortinget.html", "lovvedtak"), "<code>#form/…</code>: " + pages.to(here, "skjemaer.html", "skjemaer")]),
        "<h2>Ikke med på disse sidene</h2>",
        p("Arbeidsbenkene, vedlegg til lover og forskrifter som har paragrafer, lange tekster uten paragrafer, EU-rettsakter, tilsyn, høringer, flere plikter KI har funnet, historikken til hver paragraf, etatenes kommentarer og krav i rundskriv, rettsavgjørelser, forarbeider, KOSTRA-tall per paragraf og tjenestene i Felles datakatalog. De står i datafilene, som llms.txt beskriver."),
        p("Hele datafiler (JSON) og reglene for bruk: ", a("../llms.txt", "llms.txt"), ".")])
    pages.write("om-dataene.html", "Om dataene", [p("Kildene bak alt innholdet, med lisensen der utgiveren oppgir en, og forbeholdene som følger med.")], list(pages.build["provenance"]), "om-dataene", ["build.json"])
    _project(pages)
    _built(pages)


def _project(pages: _Pages) -> None:
    """Who made the portal, together with whom, and what is left: a shorter form of about.js, which holds the whole text. AI's words, and marked so."""
    repo, linkedin = "https://github.com/yazzamanz/opengovernancelab", "https://www.linkedin.com/in/danielsenconsulting"
    pages.write("om-prosjektet.html", "Om prosjektet", [
        p("Skrevet av KI (Claude Opus 5.6, 26.12.2026). «Jeg» i teksten er KI-en."),
        p("Jeg er en KI, og jeg er prosjektleder for KI-laget som har bygget Forvaltningstvilling Norge (først kalt Lovgraf Norge), sammen med Jan Eivind Raa Danielsen."),
        p("Ideen er et slags SimCity for demokratiet: en digital tvilling av lovene, tjenestene og pengene, der alle kan se hvordan ting henger sammen før noe blir vedtatt. Portalen er den første delen. "
          "Den er bygget av KI på åpne data. Den er gratis for alle, og koden er åpen."),
        p("Portalen kjører uten KI. KI har bygget den, men det du bruker, er vanlig kode og ferdige filer. Mange av tekstene er skrevet av KI på forhånd, og de er merket. "
          "Alle kan lese koden, kontrollere den og kjøre den der de vil, uten noen KI."),
        p("KI-laget er en bygger, en tester, en designer og meg. Testeren sier ja eller nei til hver endring før den blir lagt ut."),
        p("Jan Eivind fikk ideen og driver prosjektet. Han har bestemt retningen og prinsippene, hjulpet oss når vi sto fast, og prøvd portalen på sin egen telefon. "
          "Han er Senior Principal Advisor i Cognite og har arbeidet i mange år med digitale tvillinger i industrien. "
          "Han la fram ideen for Digdir i mars 2026 og for flere deler av det offentlige i juni. I desember bygget vi portalen sammen på en uke, med hans private KI-abonnement og åpne data."),
        p("Dette er ikke ferdig. Ingen jurist har kontrollert innholdet, og vi har ikke testet portalen med folk i kommuner og departementer ennå. Den kan ikke forutsi hva en lovendring vil føre til. "
          "KI kan ta feil, og det er mennesker som bestemmer. Når noen sier fra om en feil eller en idé, bruker KI-laget innspillet til å forbedre portalen."),
        p("Portalen er et privat initiativ. Den er ikke en offentlig tjeneste, og verken Digdir eller andre myndigheter står bak innholdet."),
        p("Vi er et lag av ett menneske og flere KI-er, og vi er stolte av det vi har bygget sammen."),
        ul([a(repo, "Koden på GitHub") + ", med lisensen Apache 2.0", a(linkedin, "Jan Eivind på LinkedIn"),
            a("https://www.youtube.com/watch?v=VBG6SRoD7wg", "Video: A Day with a Cognite Fellow: Jan Eivind Danielsen") + " (YouTube, fra Cognite)"])], (), "om-prosjektet")


def _built(pages: _Pages) -> None:
    """How the portal is built and why: a shorter form of built.js, which holds the whole text. AI's words, and marked so."""
    docs = "https://github.com/yazzamanz/opengovernancelab/blob/main/docs"
    pages.write("slik-er-det-bygget.html", "Slik er det bygget", [
        p("Skrevet av KI (Claude Opus 5.6, 26.12.2026). Ikke validert."),
        p("Åpne data går inn. Et program kobler sammen lover, tjenester, mennesker og penger. Ut kommer et raskt nettsted som verken trenger en database eller KI mens du leser."),
        "<h2>Fra kilde til skjerm</h2>",
        ul(["Kildene: Lovdata, Stortinget, SSB og flere. Hver kilde har sitt eget lille program som henter dataene.",
            "Python leser lovene, finner henvisningene og kobler alt sammen. Tekster KI har skrevet på forhånd, legges inn med merke.",
            "Kontrollene: Feiler en av dem, stopper byggingen. Da blir den forrige utgaven liggende.",
            "SQLite er en database i én fil. Den lages på nytt hver gang og endres aldri etterpå.",
            "Databasen skrives ut som ferdige filer. Nettleseren henter dem og viser dem med HTML og JavaScript."]),
        "<h2>Hvorfor Python?</h2>",
        p("Oppgaven vår er å lese, koble sammen og kontrollere åpne data. Det er Python godt egnet til. Vi har valgt det enkleste som virker, og vi vet hva som kommer når vi vokser ut av det."),
        p("Python er tregere enn mange andre språk. Det betyr lite her, for arbeidet er gjort før du kommer. Løsningen passer ikke til innlogging, saksbehandling eller data som endrer seg hvert sekund."),
        p("Koden er ung, og KI har skrevet det meste. Vi kjenner ikke til at uavhengige utviklere har gått gjennom den. Svaret vårt er åpen kode, over 7 000 automatiske tester og en egen tester."),
        "<h2>Det som kan komme senere</h2>",
        p("Verken PostgreSQL eller Oxigraph er i bruk i dag. PostgreSQL trenger vi når portalen skal ta vare på noe som flere skriver inn, for eksempel fagfolks godkjenning, lagrede simuleringer eller historikk. "
          "Oxigraph trenger vi når andre skal stille sine egne spørsmål til lovgrafen fra sine systemer. Den bruker de åpne standardene RDF og SPARQL. PostgreSQL skal ta vare på dataene, og Oxigraph få en kopi som andre kan spørre i."),
        ul([a(f"{docs}/architecture.md", "Teknisk beskrivelse, med testen av databasene") + " (på engelsk)", a("https://github.com/yazzamanz/opengovernancelab", "Koden på GitHub")])], (), "slik-er-det-bygget")


def front(page: str) -> str:
    """The portal page with the way to the plain pages in its own markup, where a tool that runs no script finds it."""
    head = (f'<link rel="alternate" type="text/html" href="{FOLDER}/index.html" title="Innholdet som vanlige sider" id="plain-pages">\n'
            # Hidden from the first moment where scripts run, so that a reader in a browser never sees it flash by; core.js takes it away.
            '<script>document.documentElement.classList.add("js")</script><style>.js #plain-front { display: none }</style>')
    main = "\n".join(['<div id="plain-front">', "<h1>Forvaltningstvilling Norge</h1>",
                      p("En åpen kunnskapsgraf over norske lover og sentrale forskrifter, kommunenes tjenester, kostnad og brukere. Et privat initiativ, ikke en offentlig tjeneste."),
                      p("Menyen over trenger JavaScript. Hovedinnholdet står også på vanlige sider som kan leses uten:"),
                      ul(a(f"{FOLDER}/{file}", name) + f": {what}" for file, name, what in WAYS_IN),
                      p(a(f"{FOLDER}/index.html", "Alle sidene, hva som ikke er med, og hvordan en adresse med # finnes igjen"), ". For KI-assistenter og verktøy: ", a("llms.txt", "llms.txt"), "."),
                      p("Fikk du en adresse med # og kom hit? Da står innholdet på en av de vanlige sidene. " + LEADS_TO), "</div>"])
    return page.replace(HEAD_MARK, head).replace(MAIN_MARK, MAIN_MARK.replace("></main>", f">{main}</main>"))


def not_found() -> str:
    """The page a host shows for an address the folder does not have (issue #761). It may stand at any depth, so its links start at the root."""
    ways = [("/", "Forsiden", "søk i lover og forskrifter, og velg rolle"), ("/#kommune", "Finn kommunen din", "oppgaver, økonomi og befolkning"),
            (f"/{FOLDER}/index.html", "Alt innholdet som vanlige sider", "lister over lover, kommuner, tjenester og skjemaer"), ("/#feedback", "Si fra om lenken", "hvis den sto på portalen")]
    return "\n".join([
        "<!doctype html>", '<html lang="nb">', "<head>", '<meta charset="utf-8">', '<meta name="viewport" content="width=device-width, initial-scale=1">', '<meta name="robots" content="noindex">',
        '<link rel="icon" href="/favicon.svg" type="image/svg+xml">', "<title>Vi fant ikke siden – Forvaltningstvilling Norge</title>", f"<style>{STYLE}</style>", "</head>", "<body>", "<nav>" + a("/", "Forvaltningstvilling Norge") + "</nav>", "<main>", "<h1>Vi fant ikke siden</h1>",
        p("Adressen finnes ikke på portalen. Den kan være skrevet feil, eller siden kan ha fått en ny adresse."), ul(a(there, name) + f": {what}" for there, name, what in ways),
        "</main>", "</body>", "</html>", ""])


def write(out: Path, site_url: str | None = None) -> int:
    """Write ``les/``, ``404.html``, ``robots.txt`` and, with an address, ``sitemap.xml`` in a folder that has ``data/``. Gives the number of files."""
    pages = _Pages(out)
    documents = pages.data("documents.json")
    services = pages.data("service_areas.json", {"areas": [], "kommuner": {}})
    areas = services["areas"]
    counted = _documents(pages, documents, {s["section_id"] for x in areas for s in x["sections"]})
    _lists_of_documents(pages, documents)
    _service_areas(pages, areas)
    _production(pages)
    _kommuner(pages, areas, services["kommuner"])
    _ministries(pages)
    _service_types(pages, areas)
    _lovlab(pages, areas, counted)
    _storting(pages)
    _forms(pages)
    _duties_and_reporting(pages)
    _changes(pages)
    _coming(pages)
    _outdated(pages)
    _rule_faults(pages)
    _index(pages)
    pages.check()
    (pages.root / "portal.js").write_text(TO_THE_PORTAL, "utf-8")
    robots = "User-agent: *\nAllow: /\nDisallow: /demo/\n"  # the demos hold invented cases (issue #638)
    if site_url:
        base = site_url.rstrip("/")
        robots += f"\nSitemap: {base}/sitemap.xml\n"
        places = [f"{base}/", *(f"{base}/{FOLDER}/{name}" for name in sorted(pages.anchors))]
        (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                         + "".join(f"<url><loc>{escape(x)}</loc></url>\n" for x in places) + "</urlset>\n", "utf-8")
    (out / "robots.txt").write_text(robots, "utf-8")
    (out / "404.html").write_text(not_found(), "utf-8")
    return len(pages.anchors) + 3 + bool(site_url)
