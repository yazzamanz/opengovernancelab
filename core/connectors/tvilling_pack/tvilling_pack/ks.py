"""KS Digital: its services, and which case systems each kommune has told it that it uses."""

from __future__ import annotations

import re
from collections import defaultdict
from html import unescape
from typing import Any

from .energy import sheet
from .web import SourceError, Web

START = "https://ksdigital.no/tjenestene/"
OVERVIEW = "https://ksdigital.no/wp-content/uploads/2026/08/Offentlig-Oversikt-over-avtaler-og-pakobling.xlsx"
EDITION = "august 2026"
# Pages under the same address that are not a service.
NOT_A_SERVICE = re.compile(r"/tjenestene/$|dokumentasjon|felles-mal|segmentsamarbeid|utbredelse|utviklingsprosjekter/$|overgang-til|fiks-digitalt-ledsagerbevis")
# The heading a column stands under, what the page calls it, and the service types it bears on.
COLUMNS = (
    (r"^Barnehage$", "barnehage", ("redusert-foreldrebetaling-i-barnehage", "barnehageplass")), (r"^SFO/AKS$", "SFO", ("redusert-foreldrebetaling-i-sfo",)),
    (r"^Egenandel praktisk bistand", "hjemmetjenester", ("helse-og-omsorgstjenester-i-hjemmet", "praktisk-bistand-og-opplaering", "hjemmesykepleie")),
    (r"^Egenandel langtidsopphold", "sykehjem", ("sykehjemsplass", "plass-i-sykehjem", "opphold-i-sykehjem", "langtidsopphold-i-sykehjem")),
    (r"^Formuesgrunnlag", "eiendomsskatt", ("fritak-for-eiendomsskatt", "innsyn-i-eiendomsskatt", "klage-paa-eiendomsskatte")),
)
HOW = "Påkoblingsmåte"
SYSTEMS = (
    (r"visma flyt barnehage", "Visma Flyt Barnehage", "Visma", "https://www.visma.com/"), (r"visma flyt skole", "Visma Flyt Skole", "Visma", "https://www.visma.com/"),
    (r"^ist", "IST Barnehage", "IST", "https://www.ist.com/no/"), (r"vigilo", "Vigilo", "Vigilo", "https://vigilo.no/"), (r"gerica", "Gerica", "Tietoevry", None),
    (r"visma profil", "Visma Profil", "Visma", "https://www.visma.com/"), (r"helseplattformen", "Helseplattformen", "Helseplattformen", None), (r"cosdoc", "CosDoc", "DIPS", None),
    (r"komtek", "Norkart Komtek", "Norkart", None), (r"^norconsult proaktiv", "Norconsult ProAktiv", "Norconsult", None),
    (r"^(ks )?fiks$", "Fiks skatte- og inntektsopplysninger", "KS Digital", None),
)
# The service types each of KS Digital's services bears on, by the last part of its address. An AI session tied them on 28 December 2026; nobody has checked them, and the pack says so.
TIES = {
    "fiks-konsesjon": ("egenerklaering-om-konsesjonsfrihet", "konsesjon-og-boplikt"), "ks-bekymringsmelding": ("bekymringsmelding-og-undersoekelse-i-barnevernet",), "ks-bibliotek": ("folkebibliotek",),
    "felles-formidlingslosning": ("folkebibliotek",), "ks-digitalt-ledsagerbevis": ("ledsagerbevis",), "ks-hjelpemiddel": ("korttidsutlaan-av-hjelpemidler",),
    "min-kommune-barnevern": ("barnevernstiltak", "hjelpetiltak-fra-barnevernet"), "chat-barnevern": ("hjelpetiltak-fra-barnevernet",), "fiks-smittevern": ("vaksinasjon-og-smittevern",),
    "tilskuddsforvaltning-2": ("generelle-tilskuddsordninger", "andre-lokale-tilskudd"), "fiks-digisos": ("oekonomisk-sosialhjelp", "oekonomisk-stoenad"),
}


def _plain(text: str) -> str:
    return unescape(re.sub(r"<[^>]+>|\s+", " ", text)).strip()


def _first(patterns: tuple[str, ...], page: str) -> str | None:
    return next((_plain(m[1]) for pattern in patterns if (m := re.search(pattern, page, re.S))), None)


def _whole_sentences(title: str, text: str) -> str:
    """The page's own description, without its title in front, and cut at the last whole sentence when the site has cut it."""
    for _ in range(2):
        text = re.sub("^" + re.escape(title) + r"\s+", "", text)
    if text.endswith(("…", "[…]")) or not re.search(r"[.!?]$", text):
        whole = re.match(r"(.*[.!?])\s", text)
        text = whole[1] if whole else re.sub(r"\s*(?:\[…\]|…)$", "", text) + " …"
    return f"{title} {text}" if re.match(r"(er|gir|gjør|letter|deler|skal) ", text) else text


def catalogue(web: Web) -> list[dict[str, Any]]:
    out = []
    for url in sorted(set(re.findall(r'href="(https://ksdigital\.no/tjenestene/[^"#]*)"', web.text(START)))):
        if NOT_A_SERVICE.search(url):
            continue
        page = web.text(url)
        title = re.sub(r"\s*[-–] (KS Digital|prosjektet)$", "", _first((r"<h1[^>]*>(.*?)</h1>", r'og:title" content="([^"]*)'), page) or "")
        text = _first((r'name="description" content="([^"]*)', r'og:description" content="([^"]*)'), page)
        if title and text:
            slug = url.rstrip("/").split("/")[-1]
            out.append({"title": title, "text": _whole_sentences(title, text), "url": url, "being_made": "utvikling" in url, "services": list(TIES.get(slug, ()))})
    if len(out) < 15:
        raise SourceError(f"KS Digital's page names {len(out)} services, and there should be over 20")
    return out


def systems(web: Web) -> list[dict[str, Any]]:
    """``{title, owner, url, kommuner, for, services}``. A name the list above does not know is left out, and so is a kommune that has told nothing."""
    rows = sheet(web.bytes(OVERVIEW))
    head, how = rows[0], rows[2]
    columns = [(i, name, services) for i, heading in enumerate(head) for pattern, name, services in COLUMNS
               if re.search(pattern, str(heading or "").strip()) and i < len(how) and str(how[i] or "").strip() == HOW]
    if {name for _, name, _ in columns} != {name for _, name, _ in COLUMNS}:
        raise SourceError("KS's overview has other columns than it had")
    used: dict[str, dict[str, set[str]]] = defaultdict(lambda: {"kommuner": set(), "for": set()})
    for row in rows[3:]:
        number = str(int(row[0]) if isinstance(row[0], float) else row[0] or "").strip().zfill(4) if row else ""
        if not re.fullmatch(r"\d{4}", number):
            continue
        for i, name, _ in columns:
            written = str(row[i] or "").strip().lower() if i < len(row) else ""
            for pattern, title, *_ in SYSTEMS:
                if written and re.search(pattern, written):
                    used[title]["kommuner"].add(number)
                    used[title]["for"].add(name)
                    break
    services = {name: ids for _, name, ids in COLUMNS}
    order = [name for _, name, _ in COLUMNS]
    return [{"title": title, "owner": owner, "url": url, "kommuner": sorted(used[title]["kommuner"]), "for": sorted(used[title]["for"], key=order.index),
             "services": [i for name in order if name in used[title]["for"] for i in services[name]]} for _, title, owner, url in SYSTEMS if title in used]


def both(web: Web, today: str) -> dict[str, Any]:
    return {"catalogue": catalogue(web), "used": systems(web), "edition": EDITION, "read_on": today}
