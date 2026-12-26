"""The portal as ordinary pages (ogl_publish.plainpages): what a reader that runs no script gets. No network."""

from __future__ import annotations

import html
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote, urljoin, urldefrag

import pytest

from ogl_publish import plainpages
from ogl_publish.build import _NOT_FOR_THESE, OPEN_DOCUMENTS
from ogl_publish.export import export
from ogl_publish.modeltext import day_nb
from ogl_publish.portal import page
from ogl_publish.store import load

from test_kommune_brief import held, with_briefs
from test_publish import R1, S1, make_build, small_graph
from test_rundskriv_comments_portal import needs_node

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site" / "portal"
BARE = "forskrift:2003-03-03-3"  # a regulation with no sections, as 1,299 documents of the pinned packs are
LETTER = "forskrift:2003-04-04-4"  # and one whose text is not divided into sections


@pytest.fixture(scope="module")
def folder(tmp_path_factory) -> Path:
    tmp = tmp_path_factory.mktemp("plain")
    graph = small_graph()
    graph["nodes"].append({"id": BARE, "type": "forskrift", "title": "Delegering av myndighet", "eli": "https://lovdata.no/eli/forskrift/2003/03/03/3", "lov_id": "2003-03-03-3"})
    letter = {"type": "outside_text", "law_id": LETTER, "after_sections": 0, "headings_above": [], "part": 1, "tables": 0}
    graph["nodes"] += [{"id": LETTER, "type": "forskrift", "title": "Vedtak om unntak", "eli": "https://lovdata.no/eli/forskrift/2003/04/04/4", "lov_id": "2003-04-04-4"},
                       {**letter, "id": f"outside_text:{LETTER}:dokument", "ordinal": 1, "title": None, "text": "Vi viser til <søknad>.\nUnntak gis.", "source_anchor": "dokument", "pictures": 1},
                       {**letter, "id": f"outside_text:{LETTER}:vedlegg-1", "ordinal": 2, "title": "Vedlegg 1", "text": None, "withheld": "private_persons", "source_anchor": "vedlegg-1", "pictures": 1}]
    next(n for n in graph["nodes"] if n["id"] == S1).update(pictures=2)
    next(n for n in graph["nodes"] if n["id"] == R1).update(pictures=1, lovdata_url="https://lovdata.no/forskrift/2002-02-02-2/§1", lovdata_url_built_by="connector")
    # issue #544: a list of acts at the top of the letter, and text from one of them under it
    graph["nodes"] += [{**letter, "id": f"outside_text:{LETTER}:kapittel-1", "ordinal": 3, "title": "Konsolidert forordning", "source_anchor": "kapittel-1",
                        "text": "►MX Forordning (EU) 2026/1890 (skal gjelde/må følges i EØS fra 1. januar 2028)\n►MZ Forordning (EU) 2026/196"},
                       {**letter, "id": f"outside_text:{LETTER}:kapittel-1-kapittel-1", "ordinal": 4, "title": "Vedlegg I", "source_anchor": "kapittel-1-kapittel-1", "text": "►MZ Furan ◄MZ"},
                       {**letter, "id": f"outside_text:{LETTER}:vedlegg-2", "ordinal": 5, "title": "Vedlegg 2", "source_anchor": "vedlegg-2", "text": "Anlegg 7 | [navn utelatt]", "names_left_out": 1}]
    export(load(make_build(tmp, graph).write(tmp / "builds"), tmp / "served"), tmp / "dist", SITE, site_url="https://example.org/")
    return tmp / "dist"


def seen(text: str) -> str:
    """What is left for a tool that drops scripts and styles."""
    return re.sub(r"(?s)<(script|style)\b.*?</\1>", "", text)


def ki_lines_without_a_source(text: str) -> list[str]:
    """The lines marked as KI's own that neither name a source with a link nor say that KI has not found this out (issue #701)."""
    lines = re.findall(r"<(?:p|li)>(?:<strong>)?(\[(?:Gjengitt av KI|Analyse fra KI|Forslag fra KI)\] .*?)(?:</strong>)?</(?:p|li)>", text, re.S)
    return [line for line in lines if not re.search(r'\(Kilde: <a href="[^"]+"[^>]*>', line) and not line.endswith(plainpages.NO_SOURCE)]


def ssb_tables_without_a_link(text: str) -> list[str]:
    """The SSB tables a page names by number outside a link (issue #701)."""
    return re.findall(r"tabell\s+\d{5}", re.sub(r"(?s)<a\b.*?</a>", "", seen(text)))


def data(folder: Path, name: str):
    return json.loads((folder / "data" / name).read_text("utf-8"))


def test_every_page_is_reached_from_the_front_page_by_links_alone(folder):
    """An assistant may follow only addresses it has been shown. It starts at the front page and never guesses."""
    found, waiting = set(), ["index.html"]
    while waiting:
        here = waiting.pop()
        if here in found:
            continue
        found.add(here)
        text = seen((folder / here).read_text("utf-8"))
        for href in re.findall(r'<a [^>]*?href="([^"]+)"', text):
            there, anchor = urldefrag(unquote(urljoin(here, html.unescape(href))))
            if re.match(r"https?:|mailto:", there) or not there.endswith(".html"):
                continue
            assert (folder / there).is_file(), f"{here} -> {href}"
            if there.startswith("les/") and anchor:
                assert f'id="{anchor}"' in (folder / there).read_text("utf-8"), f"{here} -> {href}"
            waiting.append(there)
    assert {p.relative_to(folder).as_posix() for p in (folder / "les").rglob("*.html")} <= found
    listed = re.findall(r"<loc>https://example\.org/(.*?)</loc>", (folder / "sitemap.xml").read_text("utf-8"))
    assert set(listed) == {f for f in found if f.startswith("les/")} | {""}
    assert (folder / "robots.txt").read_text("utf-8") == "User-agent: *\nAllow: /\nDisallow: /demo/\n\nSitemap: https://example.org/sitemap.xml\n"


@pytest.mark.parametrize("part, name, page", [("about.js", "ABOUT_TEXT", "om-prosjektet.html"), ("built.js", "BUILT_TEXT", "slik-er-det-bygget.html")])
def test_a_page_about_the_project_has_the_model_and_the_day_of_the_view(folder, part, name, page):
    """Issue #802: the plain page is a shorter form of the view, and its AI mark says the same, with the day as everywhere else."""
    written, model = re.search(name + r' = \{ written: "([\d-]+)", model: "([^"]+)" \}', (ROOT / "site/portal/src" / part).read_text("utf-8")).groups()
    assert f"Skrevet av KI ({model}, {day_nb(written)})." in (folder / "les" / page).read_text("utf-8")


def test_an_address_the_site_does_not_have_answers_in_norwegian_with_ways_on(folder):
    """Issue #761. The host shows 404.html at any depth, so every link starts at the root and leads to a page that is there."""
    text = (folder / "404.html").read_text("utf-8")
    assert '<html lang="nb">' in text and "<h1>Vi fant ikke siden</h1>" in text and 'content="noindex"' in text
    links = re.findall(r'<a [^>]*?href="([^"]+)"', text)
    assert {"/", "/les/index.html"} <= set(links) and all(link.startswith("/") for link in links)
    assert all((folder / (urldefrag(link)[0].lstrip("/") or "index.html")).is_file() for link in links)
    assert "404" not in (folder / "sitemap.xml").read_text("utf-8")


def test_a_kommunes_page_has_the_figures_of_the_data_files(folder):
    services, forecasts = data(folder, "service_areas.json"), data(folder, "service_area_forecasts.json")
    for line, rows in services["kommuner"].items():
        for row in rows:
            text = (folder / "les" / "kommune" / f"{row['region_code']}.html").read_text("utf-8")
            part = text[text.index(f'<h2 id="{plainpages.slug(line)}">'):].split("<h2", 2)[1]
            assert f"<td>Netto driftsutgifter, 1000 kr</td><td>{plainpages.number(row['net'])}</td>" in part
            for alternative, year, residents, net, _ in forecasts.get(line, {}).get(row["region_code"], []):
                if alternative == "MMMM" and row["residents"]:
                    assert re.search(rf"<td>{year}</td><td>{plainpages.number(residents)}</td>.*?<td>{plainpages.number(net)}</td>", part)
    assert "ikke en budsjettprognose" in text and "Tallene sier ikke hva loven krever." in text and "Et lavere tall er ikke en innsparing" in text


def test_every_link_to_another_site_opens_in_its_own_window_and_no_other_link_does(folder: Path):
    """Issue #710, on every page the export writes."""
    links = [(page.name, link) for page in (*(folder / "les").rglob("*.html"), folder / "404.html") for link in re.findall(r"<a [^>]*>", page.read_text("utf-8"))]
    outside = [x for x in links if re.search(r'href="https?://', x[1])]
    assert len(outside) > 20 and [x for x in links if ('target="_blank" rel="noopener"' in x[1]) != (x in outside)] == []


def test_a_kommunes_page_opens_with_what_ai_wrote_and_says_so_at_every_statement(tmp_path):
    """AGENTS.md rule 4: the model, the day, "Ikke validert", the kind of each statement, and a link to what it rests on."""
    export(load(with_briefs(tmp_path, held()).write(tmp_path / "builds"), tmp_path / "served"), tmp_path / "dist", SITE)
    brief = data(tmp_path / "dist", "kommune/0301.json")["brief"]
    text = (tmp_path / "dist" / "les" / "kommune" / "0301.html").read_text("utf-8")
    own = text[text.index('<h2 id="ki">'):text.index("<h2>Tjenestene kort</h2>")]
    assert text.index("<h2") == text.index('<h2 id="ki">') and own.count("Prøvemodell 1, 22.12.2026") == 2 and own.count("[Ikke validert]") == 2
    links = {f["id"]: plainpages.outward(f'<a href="{html.escape(f["url"])}">') for f in brief["facts"]}
    statements = [brief["headline"], *brief["summary"], *(c[k] for c in brief["changes"] for k in ("fact", "here")), *(d["why"] for d in brief["decisions"])]
    for s in statements:
        after = own[own.index(f"[{plainpages.KI_STATEMENTS[s['kind']]}] {html.escape(s['text'])} (Kilde: "):].split("\n")[0].split("</li>")[0]
        assert all(links[i] in after for i in s["facts"])
    for option in (o for d in brief["decisions"] for o in d["options"]):
        assert f"[Forslag fra KI] {option['field']}: {option['title']}. For: {option['gives']} Mot: {option['costs']} (Kilde: " in own
    for x in brief["patterns"]:
        assert f"[{plainpages.KI_STATEMENTS[x['kind']]}] {html.escape(x['title'])}. {html.escape(x['text'])} (Kilde: " in own
    # Issue #701: what KI is unsure of has no facts in the drafts. The page says so above the lines, and each line says it too.
    assert f"<h3>Dette er KI usikker på</h3>\n<p>{plainpages.NOT_FOUND_OUT}</p>" in own
    assert brief["unsure"] and all(f"<li>[Analyse fra KI] {html.escape(words)} {plainpages.NO_SOURCE}</li>" in own for words in brief["unsure"])
    assert ki_lines_without_a_source(own) == []
    # The check fails on the line as it stood before, and on a statement whose link is taken away.
    before = own.replace(" " + plainpages.NO_SOURCE, "")
    assert ki_lines_without_a_source(before) == [f"[Analyse fra KI] {html.escape(words)}" for words in brief["unsure"]]
    bare = re.sub(r"\(Kilde: .*?\)</strong>", "(Kilde: SSB)</strong>", own, count=1)
    assert [line.split("]")[0] for line in ki_lines_without_a_source(bare)] == [f"[{plainpages.KI_STATEMENTS[brief['headline']['kind']]}"]
    assert all(f"<li>[{'Fakta' if f['from'] == 'build' else 'Gjengitt av KI'}] {html.escape(f['statement'])} (Kilde: {links[f['id']]}" in own for f in brief["facts"])
    # A tool may quote one line alone, so every line but the page's own four (who wrote it, "Alternativer", what KI has not found out, the end) has its mark in front.
    lines = re.findall(r"<(?:p|li|h4)>(.*?)</(?:p|li|h4)>", own, re.S)
    unmarked = [line for line in lines if not re.match(r"(?:<strong>)?\[(?:Fakta|Gjengitt av KI|Analyse fra KI|Forslag fra KI|Skrevet av KI)\] ", line)]
    assert {line.split(" ")[0] for line in unmarked} == {"Skrevet", "Alternativer", "Dette", "Slutt"} and len(unmarked) == 3 + len(brief["decisions"])
    assert ", med oppsummering fra KI" in (tmp_path / "dist" / "les" / "kommuner.html").read_text("utf-8")


def test_a_kommunes_page_has_its_key_figures_and_residents(folder):
    whole = data(folder, "kommune/0301.json")
    text = (folder / "les" / "kommune" / "0301.html").read_text("utf-8")
    assert whole["brief"] is None and 'id="ki"' not in text
    economy, residents = text[text.index('<h2 id="okonomi">'):].split("</table>")[0], text[text.index('<h2 id="innbyggere">'):].split("</table>")[0]
    assert whole["key_figures"] and whole["population"]
    # Issue #701: each SSB table named is a link to that table.
    table = lambda n: f'(<a href="https://www.ssb.no/statbank/table/{n}" target="_blank" rel="noopener">SSB, tabell {n}</a>'
    assert table("12143") + ")</caption>" in economy and table("14746") + ")</caption>" in residents
    assert table("12051") + ")</caption>" in text and table("11906") + ")." in text
    assert ssb_tables_without_a_link(text) == []
    assert ssb_tables_without_a_link(text.replace(table("12143"), "(SSB, tabell 12143", 1)) == ["tabell 12143"]   # the check fails on the caption as it stood before
    for figure in whole["key_figures"]:
        if figure["value"] is not None:
            assert f"<th scope=\"col\">{figure['year']}</th>" in economy and f"<td>{plainpages.number(figure['value'])}</td>" in economy and f"<td>{plainpages.number(figure['country'])}</td>" in economy
    for row in whole["population"]:
        assert re.search(rf"[>( ]{plainpages.number(row['residents'])}[<) ]", residents), row
    houses = text[text.index('<h2 id="bygg">'):text.index('<h2 id="innbyggere">')]
    assert [h["year"] for h in whole["buildings"]] == ["2024", "2025"] and "<td>40</td>" in houses and "<td>112</td>" in houses and "931 822 kvadratmeter i 2025" in houses
    own, marks = (SITE / "src" / "kommune.js").read_text("utf-8"), (SITE / "src" / "ki.js").read_text("utf-8")
    assert all(f'{key}: ["{name}", "{means}"]' in own for key, (name, means) in plainpages.ECONOMY.items())
    assert "const KI_STATEMENTS = { " + ", ".join(f'{k}: "{v}"' for k, v in plainpages.KI_STATEMENTS.items()) + " };" in marks


def test_drafts_keep_their_mark_and_the_laws_own_text_is_whole(folder):
    for t in data(folder, "service_types.json"):
        text = (folder / "les" / "tjeneste" / f"{plainpages.slug(t['id'])}.html").read_text("utf-8")
        by = f"{t['generated_by']['model']} {t['generated_by']['version']}, {plainpages.day(t['drafted'])}"
        assert f"Utkast skrevet av KI ({by}). [Ikke validert]" in text
        assert by in (folder / "les" / "tjenester.html").read_text("utf-8")
    for file in (folder / "data" / "doc").glob("*.json"):
        whole = json.loads(file.read_text("utf-8"))
        text = "".join(p.read_text("utf-8") for p in (folder / "les" / "dokument").glob(f"{file.stem}*.html"))
        for section in whole["sections"]:
            for line in filter(str.strip, (section["text"] or "").splitlines()):
                assert f"<p>{html.escape(line)}</p>" in text
    duties = data(folder, "duties.json")
    assert duties and "Kandidat til plikt for kommunen, funnet av et program [Ikke validert]" in text + "".join(p.read_text("utf-8") for p in (folder / "les" / "dokument").iterdir())


def test_a_law_page_says_what_stands_outside_its_sections(folder):
    """Annexes have files of their own (issue #515). A page that kept quiet about them would pass for the whole law."""
    files = {f.stem for f in (folder / "data" / "outside_text").glob("*.json")}
    assert files
    for file in (folder / "data" / "doc").glob("*.json"):
        outside = json.loads(file.read_text("utf-8")).get("outside_texts") or []
        if file.stem in (BARE.replace(":", "-"), LETTER.replace(":", "-")):
            continue
        text = "".join(p.read_text("utf-8") for p in (folder / "les" / "dokument").glob(f"{file.stem}*.html"))
        assert ("Vedlegg og annen tekst utenfor paragrafene</h2>" in text) == bool(outside)
        assert (f"data/outside_text/{file.stem}.json" in text) == any(o["characters"] for o in outside)
        assert all(html.escape(o["title"]) in text for o in outside[:plainpages.NAMED] if o["title"])


def test_a_picture_that_is_left_out_is_told_of_with_the_way_to_it(folder):   # issue #516
    pages = {f.stem: f.read_text("utf-8") for f in (folder / "les" / "dokument").iterdir()}
    many = re.search(r'<p>Her har loven 2 bilder eller figurer som ikke vises her\. <a href="([^"]+)"[^>]*>Se dem hos Lovdata</a>', pages["law-2001-01-01-1"])
    one = re.search(r'<p>Her har forskriften et bilde eller en figur som ikke vises her\. <a href="([^"]+)"[^>]*>Se det hos Lovdata</a>', pages["forskrift-2002-02-02-2"])
    assert many[1] == "https://lovdata.no/eli/lov/2001/01/01/1" and unquote(one[1]) == "https://lovdata.no/forskrift/2002-02-02-2/§1"
    assert sum(text.count("som ikke vises her") for text in pages.values()) == 3   # those two, and the letter's


def test_the_start_page_does_not_say_that_the_years_texts_are_missing(folder):
    """The years' pages have the short texts that are not divided into sections; only annexes and long texts are left out (issue #562)."""
    text = (folder / "les" / "index.html").read_text("utf-8")
    left_out = text[text.index("Ikke med på disse sidene"):]
    assert "vedlegg til lover og forskrifter som har paragrafer, lange tekster uten paragrafer" in left_out and "annen tekst utenfor paragrafene" not in left_out


def test_a_section_names_what_refers_to_it_and_what_a_regulations_basis_covers(folder):
    """A reader that has only this page asked which provisions refer to a section, and which part of a regulation rests on it."""
    text = (folder / "les" / "dokument" / "law-2001-01-01-1.html").read_text("utf-8")
    own = text[text.index('<h3 id="paragraf-1">'):].split("<h3 ")[1]
    rows = [r for r in data(folder, "doc/law-2001-01-01-1.json")["referred_by"] if r[4] == S1]
    assert {r[0] for r in rows} >= {"HENVISER_TIL"}
    line = own[own.index("som viser hit ("):].split("</li>")[0]
    assert line.startswith("som viser hit (2): samme dokument § 2; <a href=") and line.endswith("§ 1")
    assert "Hjemmelen er oppgitt for hele forskriften, ikke for hver paragraf i den: <a href=" in text


def test_references_to_a_section_are_named_by_document_and_the_long_lists_counted():
    class Pages:
        document_page = {f"{k}:{n}": f"{k}-{n}.html" for k in ("law", "forskrift") for n in range(9)}

        def to(self, here, there, words):
            return f"[{words}]"

    titles = {d: d.replace(":", " ") for d in Pages.document_page}
    row = lambda d, at, *more: ["HENVISER_TIL", d, at and f"section:{d}:{at}", at, "x", "", *more]
    said = plainpages._who_refers(Pages(), "x", "law:1", [row("forskrift:2", "10"), row("forskrift:2", "2"), row("law:3", None, None, "remarks"), row("law:1", "4", "7"), row("law:3", None, None, "outside_sections")], 5, titles)
    assert said == ("Steder som viser hit (5): samme dokument § 4 (merket lenke: den kan gå til feil dokument); [law 3] i merknadene, utenfor paragrafene; [forskrift 2] § 2, § 10")
    many = plainpages._who_refers(Pages(), "x", "law:1", [row(d, "1") for d in sorted(titles)][:plainpages.REFERRING + 1], 11, titles)
    assert many.startswith("Bestemmelser som viser hit (11): ") and many.count("§ 1") == plainpages.REFERRING and many.endswith("; og 1 dokument til i datafilen")


def test_documents_without_sections_stand_on_one_page_a_year(folder):
    """Their own pages would take a tenth of the files a host lets the folder have."""
    page_of_year, anchor = folder / "les" / "dokument" / "uten-paragrafer-2003.html", BARE.replace(":", "-")
    text = page_of_year.read_text("utf-8")
    assert f'<h2 id="{anchor}">Delegering av myndighet</h2>' in text and "Vi har bare tittelen, ingen tekst." in text and f"data/doc/{anchor}.json" in text
    assert not (folder / "les" / "dokument" / f"{anchor}.html").exists()
    own = text[text.index(f'<h2 id="{LETTER.replace(":", "-")}">'):]
    assert own.count("som ikke vises her") == 1   # not on the text that is held back
    assert own.count("Et navn er tatt ut av teksten her") == 1 and re.search(r'<h3>Vedlegg 2</h3>\n<p>Et navn er tatt ut .{0,120}<a href="https://lovdata.no/eli/forskrift/2003/04/04/4"[^>]*>Les hele teksten hos Lovdata</a></p>\n<p>Anlegg 7 \| \[navn utelatt\]</p>', own)   # issue #546
    assert "<p>Vi viser til &lt;søknad&gt;.</p>\n<p>Unntak gis.</p>\n<h3>Vedlegg 1</h3>\n<p>Teksten vises ikke, fordi den kan navngi privatpersoner.</p>" in own
    assert f'href="dokument/uten-paragrafer-2003.html#{anchor}"' in (folder / "les" / "forskrifter-2003.html").read_text("utf-8")


@needs_node
def test_the_portals_own_address_for_a_document_is_a_page_that_is_there(folder):
    share = (SITE / "src" / "share.js").read_text("utf-8")
    script = """const document = { getElementById: () => ({}) }, location = { origin: "", pathname: "/" };
const view = { querySelector: s => s.includes("2001-01-01-1") ? {} : null };\n""" + share[share.index("const PLAIN_LISTS"):share.index("// The document a section's page")] + """
console.log(JSON.stringify(["#document/law%3A2001-01-01-1", "#document/forskrift%3A2003-03-03-3", "#screening-doc/law%3A2001-01-01-1/regulations_under"].map(h => plainAddress(h, null))));"""
    whole, bare, counted = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert (folder / whole.lstrip("/")).is_file()
    assert counted == whole   # what is counted stands after the document in the address and is no part of the page's name
    file, anchor = bare.lstrip("/").split("#")
    assert f'id="{anchor}"' in (folder / file).read_text("utf-8")


@needs_node
def test_an_address_copied_from_the_portal_opens_the_view_in_a_browser(folder):
    """The page before the # is for an assistant; les/portal.js sends a browser on, and leaves the pages' own anchors alone."""
    share = (SITE / "src" / "share.js").read_text("utf-8")
    lists = share[share.index("const PLAIN_LISTS = {"):share.index("};", share.index("const PLAIN_LISTS = {"))]
    assert sorted(plainpages.VIEWS) == sorted(n for n in re.findall(r'^  "?([a-z-]*)"?: "', lists, re.M) if n)
    anchors = {i for path in (folder / "les").rglob("*.html") for i in re.findall(r' id="([^"]+)"', path.read_text("utf-8"))}
    assert anchors and not anchors & set(plainpages.VIEWS) and not any("/" in i for i in anchors)
    for path in (folder / "les").rglob("*.html"):
        script = re.search(r'<script src="([^"]+)"></script>', path.read_text("utf-8"))
        assert (path.parent / script[1]).resolve() == (folder / "les" / "portal.js").resolve()
    hashes = ["", "#document/law%3A2001-01-01-1", "#lover", *(f"#{i}" for i in sorted(anchors)[:20])]
    run = """const at = []; for (const hash of %s) { let to = null; const location = { hash, replace: x => { to = x; } }, document = { currentScript: { src: "https://x.no/les/portal.js" } };
new Function("location", "document", %s)(location, document); at.push(to); } console.log(JSON.stringify(at));""" % (json.dumps(hashes), json.dumps((folder / "les" / "portal.js").read_text("utf-8")))
    sent = json.loads(subprocess.run(["node", "-e", run], capture_output=True, text=True, check=True).stdout)
    assert sent[:3] == [None, "https://x.no/#document/law%3A2001-01-01-1", "https://x.no/#lover"] and set(sent[3:]) == {None}


def test_every_page_with_data_names_an_openable_source_and_the_day(folder):
    for path in (folder / "les").rglob("*.html"):
        text = path.read_text("utf-8")
        assert "Lover per " in text and text.count("<h1>") == 1 and "undefined" not in text and ">None<" not in text
        if path.name not in ("index.html", "om-prosjektet.html", "slik-er-det-bygget.html"):   # the pages about the project show nothing from a source
            assert "Åpne kilden: " in text, path
    core = (SITE / "src" / "core.js").read_text("utf-8")
    listed = re.findall(r'^  \["([^"]+)", "([^"]+)", "([^"]+)"\],$', core[core.index("const SOURCE_PAGES"):core.index("const sourcePage")], re.M)
    assert listed == plainpages.SOURCE_PAGES


def test_a_long_law_goes_on_over_several_pages_with_every_section_once():
    sections = [{"id": n, "text": "x" * 25_000} for n in range(7)]
    parts = plainpages._in_parts(sections)
    assert [s["id"] for part in parts for s in part] == list(range(7)) and len(parts) == 4
    assert plainpages._in_parts([]) == [[]]


def test_a_link_that_leads_nowhere_stops_the_export(folder, monkeypatch):
    pages = plainpages._Pages(folder)
    pages.anchors = {"a.html": {"here"}}
    pages.to("a.html", "a.html#here", "x")
    pages.check()
    pages.to("a.html", "a.html#gone", "x")
    with pytest.raises(plainpages.PlainPageError, match="a.html#gone"):
        pages.check()


def test_the_page_served_beside_the_api_has_an_empty_main_area_and_offers_no_plain_pages():
    joined = page(SITE)
    assert plainpages.HEAD_MARK in joined and plainpages.MAIN_MARK in joined and 'id="plain-pages"' not in joined
    front = plainpages.front(joined)
    assert 'id="plain-pages"' in front and '<main id="view" class="wrap" tabindex="-1"><div id="plain-front">' in front


def test_a_licence_is_named_only_where_the_publisher_states_one(folder):
    """The register of forms has no licence its publisher has stated, so the line gives the ground and not NLOD (AGENTS.md rule 6)."""
    pages = plainpages._Pages(folder)
    line = plainpages.source_line(pages, {"source": "brreg-oppgaveregisteret", "attribution": "Kilde: Brønnøysundregistrene, Oppgaveregisteret.",
                                          "licence": "NLOD-2.0 (not confirmed by the publisher)", "licence_verified": False, "reuse_basis": OPEN_DOCUMENTS})
    assert "Lisens" not in line and "NLOD" not in line
    assert "Vi kan bruke innholdet fordi dokumenter fra offentlige organer er åpne (offentleglova § 7). Dette er vår lesning" in line
    stated = plainpages.source_line(pages, {"source": "x", "attribution": "Kilde: X", "licence": "NLOD-2.0", "reuse_basis": None})
    assert stated.startswith("Kilde: X. Lisens: NLOD-2.0.") and "Vi kan bruke" not in stated


def test_the_plain_pages_give_the_ground_in_the_portals_own_words():
    core = (ROOT / "site/portal/src/core.js").read_text(encoding="utf-8")
    for basis, words in plainpages.REUSE_GROUNDS.items():
        assert f'"{basis}": "{words}"' in core
    assert f'"{plainpages.OUR_READING}"' in core


def test_the_portal_and_the_plain_pages_agree_on_what_is_no_stated_licence():
    core = (ROOT / "site/portal/src/core.js").read_text(encoding="utf-8")
    assert f"const NOT_FOR_THESE = /{_NOT_FOR_THESE.pattern}/;" in core


def test_text_to_be_followed_only_from_a_later_date_is_said_to_be_so(folder):
    """In the words of the portal's own page (issue #544), with a link to the list; the list itself has no such words above it (issue #628)."""
    page = next(t for f in (folder / "les").rglob("*.html") if "►MZ Furan ◄MZ" in (t := f.read_text("utf-8")))
    before = page[:page.index("►MZ Furan ◄MZ")]
    at = re.search(r'<h3 id="([^"]+)">Konsolidert forordning</h3>', before).group(1)
    assert at == LETTER.replace(":", "-") + "-tekst-3"
    undated = ("<p>►MZ viser tekst fra forordning (EU) 2026/196. Listen over rettsakter i forskriften sier ikke fra hvilken dato den skal følges i EØS. "
               f'<a href="../dokument/uten-paragrafer-2003.html#{at}">Se listen</a>.</p>')
    assert before.count("viser tekst fra") == 1 and before.rstrip().endswith(undated + "\n<p>")   # once, above the text under the list
    own = before[before.index(f'<h3 id="{at}">'):before.index("<h3", before.index(f'<h3 id="{at}">') + 1)]
    assert "►MX Forordning (EU) 2026/1890 (skal gjelde/må følges i EØS fra 1. januar 2028)" in own and "viser tekst fra" not in own   # the list says it itself


def test_a_section_under_a_list_links_to_where_the_documents_last_page_names_the_list():
    """A document with sections has the list among its texts outside the sections, named at the foot of its last page (issue #628)."""
    pages = plainpages._Pages.__new__(plainpages._Pages)
    pages.links = []
    row = {"id": "section:x", "later_acts": [{"mark": "MZ", "act": "Forordning (EU) 2026/196", "followed_from": "2026-08-18", "list_id": "outside_text:x:kapittel-1"}]}
    [line] = plainpages._later_lines(row, lambda _: pages.to("dokument/x.html", f"dokument/x-3.html#{plainpages.OUTSIDE_AT}", "Listen står blant tekstene utenfor paragrafene"))
    assert line == ("<p>►MZ viser tekst fra forordning (EU) 2026/196. Den skal følges i EØS fra 18.8.2026, etter listen over rettsakter i forskriften. "
                    '<a href="../dokument/x-3.html#utenfor-paragrafene">Listen står blant tekstene utenfor paragrafene</a>.</p>')
    assert pages.links == [("dokument/x.html", "dokument/x-3.html#utenfor-paragrafene")]   # the export checks that the address is there
    assert plainpages._later_lines({**row, "id": "outside_text:x:kapittel-1"}, lambda _: "never asked") == []


def test_every_page_names_an_icon_that_is_there(folder):
    """Without one a browser asks for /favicon.ico, which the folder does not hold. An SVG is text, so the privacy check can read it."""
    pages = [folder / "index.html", *(folder / "les").rglob("*.html")]
    assert len(pages) > 5
    for path in pages:
        icon = re.search(r'<link rel="icon" href="([^"]+)"', path.read_text("utf-8"))
        assert icon and (path.parent / icon[1]).resolve() == (folder / "favicon.svg").resolve(), path
    assert (folder / "favicon.svg").read_text("utf-8").startswith("<svg ")
    assert '<link rel="icon" href="/favicon.svg"' in (folder / "404.html").read_text("utf-8")
