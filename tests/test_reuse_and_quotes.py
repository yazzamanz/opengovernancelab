"""Public bodies' texts are quoted with their source and the ground for reuse (issue #456). No network."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from ogl_publish.build import NOT_PROTECTED, OPEN_DOCUMENTS, PUBLIC_STATEMENTS, REUSE_BASES, REUSE_NOTE, Build, BuildFailed, Input, licence_stated
from ogl_publish.quoting import LONGEST_PARAGRAPH, LONGEST_SENTENCE, may_be_quoted, quotable, quote_with
from ogl_publish import __main__ as command
from ogl_publish.steps import rundskrivcomments as rc
from ogl_publish.tables import Column, Table

from test_guidance_documents import PAGES, SITE, S1, S2, needs_node, page, with_guidance
from test_publisher_documents import pd
from test_rundskriv_comments_portal import find, render, text

RULE = "Kommunen skal vurdere hver sak for seg, jf. barnehageloven § 30 første ledd."


# --- the ground for reuse -----------------------------------------------------------------------------------------------

def built(tmp_path: Path, **terms) -> list[dict]:
    tmp_path.mkdir(parents=True)
    path = tmp_path / "x.jsonl"
    path.write_text("{}\n", "utf-8")
    build = Build([Input(name="x", path=str(path), source="udir", attribution="Kilde: U", **{"licence": None, "licence_verified": False, **terms})])
    build.add(Table(name="shown", description="d", sources=("x",), key=("id",), columns=(Column("id", nullable=False, description="d"),)), [{"id": "a"}])
    try:
        manifest = build.write(tmp_path / "builds") / "build.json"
    except BuildFailed:
        manifest = next((tmp_path / "builds").glob("b*/build.json"))
    said = json.loads(manifest.read_text("utf-8"))
    assert said["inputs"][0]["reuse_basis"] == terms.get("reuse_basis") and (said["inputs"][0]["reuse_note"] == REUSE_NOTE) == bool(terms.get("reuse_basis")) and said["passed"] == all(c["passed"] for c in said["checks"])
    return [c["check"] for c in said["checks"] if not c["passed"]]


@pytest.mark.parametrize("licence", [None, "NLOD-2.0 (not stated for these files by the publisher)", "NLOD-2.0 (not confirmed by the publisher)",
                                     "NLOD (as Helsedirektoratet states it for its open data; not marked verified for these pages)"])
def test_a_source_with_no_stated_licence_and_no_ground_for_reuse_stops_the_build(tmp_path: Path, licence):
    assert not licence_stated(licence)
    assert [c.split(":")[0] for c in built(tmp_path / "a", licence=licence)] == ["terms"]
    assert built(tmp_path / "b", licence=licence, reuse_basis="because we want to") != []
    assert built(tmp_path / "c", licence=licence, reuse_basis=OPEN_DOCUMENTS) == [] == built(tmp_path / "d", licence=licence, reuse_basis=NOT_PROTECTED)


@pytest.mark.parametrize("terms", [{"licence": "NLOD-2.0", "licence_verified": True}, {"licence": "CC-BY-4.0 (as SSB states it; not marked verified in the contract)"}])
def test_a_licence_the_publisher_states_needs_no_ground_and_a_ground_never_stands_in_for_one(tmp_path: Path, terms):
    assert built(tmp_path / "a", **terms) == []
    assert len(built(tmp_path / "b", **terms, reuse_basis=OPEN_DOCUMENTS)) == 1


def test_every_source_the_command_line_reads_names_its_licence_or_its_ground():
    """The build's own check sees only the inputs a build is given; this reads all of them in the code."""
    calls = [{k.arg: k.value for k in node.keywords} for node in ast.walk(ast.parse(Path(command.__file__).read_text("utf-8")))
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "Input"]
    written = [c for c in calls if isinstance(c["licence"], ast.Constant)]
    assert len(written) > 15 and all(("reuse_basis" in c) != licence_stated(c["licence"].value) for c in written)
    assert all("reuse_basis" in c for c in calls if not isinstance(c["licence"], ast.Constant))   # KOR and the publishers' documents: decided when the build runs


def test_no_publisher_of_documents_is_marked_as_licensed_by_the_ground():
    assert all(p.licence is None and p.licence_verified is False and p.reuse_basis == PUBLIC_STATEMENTS for p in rc.DOCUMENTS)
    assert PUBLIC_STATEMENTS.split("; ") == ["åndsverkloven § 14 første ledd", "offentleglova § 7", "åndsverkloven § 29"]   # the main ground first


# --- what can be quoted ---------------------------------------------------------------------------------------------------

def test_a_short_paragraph_is_quoted_whole_and_a_long_one_by_the_sentences_that_cite():
    short = "Dette gjelder alle barnehager. " + RULE
    assert quotable({"text": short}) == [short]
    long = "Dette gjelder alle barnehager i landet. " * (LONGEST_PARAGRAPH // 40) + RULE + " Det er alt."
    assert quotable({"text": long}) == [RULE]


@pytest.mark.parametrize("text", [
    "Barnehageloven § 30 – Kommunens tilsyn med barnehagene",                                   # a heading: no sentence
    "Se § 30.",                                                                                 # says no more than the citation
    "Dette sier barnehageloven § 30 om kommunens plikter:",                                    # goes on somewhere else
    "kan kommunen gi pålegg om retting etter barnehageloven § 30.",                             # starts in the middle
    "Loven sier i § 30 at «kommunen skal føre tilsyn med virksomheten.",                        # a quotation that is not closed
    "«Kommunen skal føre tilsyn med virksomheten etter § 30.»",                                 # all of it someone else's words
    "Foto: Prøve Prøvesen. Barnehagen drives etter barnehageloven § 30.",                       # a third party's work
    "Ta kontakt med Prøve Prøvesen om barnehageloven § 30 før fristen går ut.",                 # names someone
    "Send klagen etter barnehageloven § 30 til post@example.org innen tre uker.",               # an address
    "Kompetansekrava1 for lærarar står i opplæringslova § 17-3 og i forskrifta.",               # a note's number has run into the word
    "Kapittel 12&nbsp;kan brukes sammen med barnehageloven § 30 av kommunen.",                 # broken markup on the page
    "Dette følger av barnehageloven § 30 første ledd og § 31 andre ledd.",                      # does not say what
    "Kommunen skal føre tilsyn med barnehagene og gi råd til eierne.",                           # cites nothing
    "Kommunen " + "og kommunen " * (LONGEST_SENTENCE // 11) + "skal føre tilsyn etter § 30.",   # nothing is shortened, so it is left out
])
def test_what_is_not_whole_sentences_of_the_bodys_own_is_not_quoted(text: str):
    assert quotable({"text": text}) == []


def test_what_a_page_sets_out_as_a_quotation_is_not_quoted_as_its_own():
    assert quotable({"text": RULE}) == [RULE] and quotable({"text": RULE, "quotes_others": True}) == []


@pytest.mark.parametrize("text", [
    "En barnehageeier jobbet som daglig leder i barnehagen, og lønnen var et brudd på barnehageloven § 14 a.",
    "Barnehagen var belastet kostnader uten dokumentasjon. Dette var brudd på barnehageloven § 14 a første ledd.",
    "KD var også enig med Udir i at kostnadene ikke kan belastes etter barnehageloven § 14 a.",
    "Retten mente at barnehagen pålegges å sikre bevis etter barnehageloven § 14 a.",
    "Vedtaket om tilbakebetaling til kommunen ble opprettholdt etter barnehageloven § 56.",
])
def test_a_case_that_a_guide_retells_is_not_quoted(text: str):
    """From Udir's guide on private barnehager, where such cases stand among the rules."""
    assert quotable({"text": text}) == []


@pytest.mark.parametrize("text", [
    "Hun har rett til stønad etter sosialtjenesteloven § 18 fra den dagen.", "Dere spør om sosialtjenesteloven § 18 gjelder for studenter.",
    "I denne saken er vilkårene i sosialtjenesteloven § 18 oppfylt.", "Vi viser til brev av 14.03.2018 om sosialtjenesteloven § 20.",
    "Statsforvalteren vurderer at flyttingen kan skje etter straffeloven § 17.", "Uten betydning er hvordan region nord oppfatter barnevernloven § 4-26.",
    "Statsforvalteren mener at sosialtjenesteloven § 18 ikke gjelder her.", "Vedtaket etter sosialtjenesteloven § 18 gjaldt Prøve og familien.",
    "Mor fikk avslag etter barnevernsloven § 9-1 om samvær.", "Kan det settes vilkår til stønad etter sosialtjenesteloven § 19?",
    "Pårørende kan ikke få innsyn i saken til en avdød ungdom etter forvaltningsloven § 13 a.", "Direktoratet for noe ber om avklaring av barnevernsloven § 4-4 for barn.",
    "Konkret ønskes det svar på om reisen dekkes etter sosialtjenesteloven § 18.", "Og om organet kan fatte vedtak etter sosialtjenesteloven § 17 for kommunen.",
    "Kommunen betalte 14 000 kroner etter sosialtjenesteloven § 18 i mai.", "Personen flyttet til kommune B etter sosialtjenesteloven § 3.",
])
def test_a_letters_sentence_on_a_case_or_from_the_asker_is_not_quoted(text: str):
    assert quotable({"text": text}, letters=True) == [] and not may_be_quoted(text, letters=True)


@pytest.mark.parametrize("text", [
    "Etter Statsforvalterens vurdering er rusmiddeltesting av barn uttømmende regulert i rettighetsforskriften § 19.",
    "Videre vurderer fylkesmannen at undersøkelsen er regulert i barnevernloven § 4-3 annet ledd.",
    "Når legesjekken først lar seg gjennomføre, viser fylkesmannen til at det følger av rettighetsforskriften § 8.",
    "Dersom ufrivillige turer kan hjemles i rettighetsforskriften § 22, ber Helsetilsynet om en presisering av dette.",
    "Helsetilsynet ber direktoratet klargjøre hvilke tiltak som er lovlige etter rettighetsforskriften § 13.",
    "Bufetat viser til at barnevernstjenesten har plikt til dette etter barnevernloven § 3-2 a.",
    "Bufetat har videre henvist til at vedtak etter barnevernloven § 4-4 fjerde ledd har et annet formål.",
    "Regionen viste til at det kun er barnevernloven § 4-25 annet ledd som hjemler dette.",
    "Som regionen gjør rede for, er hovedregelen etter § 5 i forskrift om fosterhjem at hjemmet godkjennes først.",
    "Barneverntjenesten vurderer at det ikke er andre hjemler enn barnevernloven § 4-6 annet ledd.",
    "Vi hos Fylkesmannen undrer oss over hvordan dette kan forstås etter barnevernloven § 4-23.",
    "I følge direktoratet fremholder Fylkesmannen at det ikke er nødvendig etter barnevernloven § 5-8.",
    "Lagmannsretten anså vedtaket for å være iverksatt etter barnevernloven § 6-8 i den saken.",
    "Lovavdelingen i Justis- og beredskapsdepartement (Lovavdelingen) viser til at hovedregelen følger av tvisteloven § 36-9.",
    "Kunnskapsdepartementet uttaler at dette følger av barnehageloven § 30 første ledd.",
    "«Tar vedkommende opphold» i sosialtjenesteloven § 3 tredje ledd, eller om adgangen til refusjon er begrenset.",
    "Bufdir viser til at ordlyden i barnevernsloven § 2-3 er klar på dette punktet.",             # in the ministry's letter
    "De påpeikar at deltakarar må få dekka slike utgifter etter sosialtenestelova §§ 18 og 19.",
    "Det bes også om en presisering av hva det betyr å åpne sak etter barnevernloven § 4-2 a.",
    "Spørsmålene er knyttet til planer som brukes etter barnevernloven § 4-12 for enkelte ungdommer.",
    "Begge sakene handlet om tilfeller hvor en ungdom samtykket til plassering etter barnevernloven § 4-26.",
    "Brukeren har dermed fått varsel om at stønaden kan bli redusert etter forvaltningsloven § 35.",
    "Det har hendt at ansatte har brukt tvang etter rettighetsforskriften § 14 for å hente barnet.",
])
def test_what_another_body_says_and_what_happened_is_not_quoted_from_a_letter(text: str):
    """Found in the real letters, most of them by QA on the pull request, and shown there as the directorate's own view."""
    assert quotable({"text": text}, letters=True) == []


@pytest.mark.parametrize("text", [
    "Ved tvist mellom kommunene er det fylkesmannens oppgave etter barnevernloven § 8-3 å avgjøre hvem som har ansvaret.",
    "Den som mener at rettigheter etter loven er brutt kan klage til statsforvalteren, jf. pbrl § 7-2.",
    "Etter rettighetsforskriften § 27 kan barn og foreldre klage dersom de mener det er begått brudd på forskriften.",
    "Direktoratet legger til grunn at et vedtak om godkjenning er et enkeltvedtak, jf. forvaltningsloven § 2.",
    "Etter vår vurdering kan institusjonen godkjennes etter barnevernloven § 4-12 på samme måte.",
    "For å sikre en forsvarlig standard kan departementet gi forskrifter om krav til institusjonene, jf. barnevernloven § 5-10.",
])
def test_the_directorates_own_view_and_the_tasks_of_other_bodies_are_still_quoted(text: str):
    assert quotable({"text": text}, letters=True) == [text]


def test_a_letters_sentence_on_the_law_in_general_is_quoted_without_the_case_beside_it():
    general = "Nav-kontoret kan sette vilkår til stønad etter sosialtjenesteloven § 19."
    assert quotable({"text": "Hun søkte etter § 18. " + general + " Mor har klaget etter § 47."}, letters=True) == [general]


@pytest.mark.parametrize("text", [
    "slutten av en setning. 3.2 Utmåling etter sosialtjenesteloven § 18 Tjenestene er behovsbaserte.",       # a numbered heading
    "slutten av en setning. Krav til avtale Minstekravet følger av arbeidsmiljøloven § 14-6.",                # a heading without a number
    "slutten av en setning. Den som har oppholdsrett 3 Utlendingsloven § 111 kan søke.",                      # a footnote
    "slutten av en setning. Kontoret skal gi råd ; vurdere stønad etter § 19 for alle.",                      # points of a list
    "slutten av en setning. Veilederen gjelder tjenesten i sosialtjenesteloven § 17. § 17.",                 # the law's own heading follows
    "Loven § 18 er slutten av en setning på siden før.",                                                      # the page starts here
])
def test_a_line_that_has_run_into_a_sentence_of_a_pdf_is_not_quoted(text: str):
    assert quotable({"text": text}, from_pdf=True) == []


def test_a_sentence_ends_after_a_sections_number_and_not_after_an_abbreviation():
    text = "Fylkeskommunen fatter vedtak etter opplæringslova § 18. Rundskriv nr. 35 har mer om dette, jf. Prop. 57 L om loven og § 19. Det er alt."
    assert quotable({"text": text}, letters=True) == ["Fylkeskommunen fatter vedtak etter opplæringslova § 18.", "Rundskriv nr. 35 har mer om dette, jf. Prop. 57 L om loven og § 19."]


def test_a_quote_has_the_words_of_its_own_citation():
    quotes = ["Kravet i prøveloven § 3-1 gjelder.", "Kravet i prøveloven § 3 gjelder.", "Kravet i prøveloven § 30 gjelder."]
    assert quote_with("prøveloven § 3", quotes) == quotes[1] and quote_with("prøveloven § 4", quotes) is None and quote_with("", quotes) is None


# --- the row, the stored copy and the answers --------------------------------------------------------------------------------

def quotes(build) -> dict[tuple[str, str], tuple]:
    return {(r["page_url"].removeprefix(SITE), r["section_id"]): (r["quote"], r["quote_url"]) for r in build.rows("rundskriv_comment") if r["input"] == rc.UDIR.input}


def test_the_row_has_the_first_passage_that_can_be_quoted_and_the_address_of_its_heading(tmp_path: Path):
    said = "Skolen skal gi melding om prøven, jf. prøveloven § 1."
    pages = [page("ansvar", [("Hvem", "Prøveloven § 1"), ("Melding", said), ("Mer", "Skolen skal også følge prøveloven § 1 om frister.")])]
    build = with_guidance(tmp_path, pages)
    assert quotes(build) == {("ansvar/", S1): (said, SITE + "ansvar/#melding")}
    [row] = [r for r in build.rows("rundskriv_comment") if r["quote"]]
    assert row["heading"] == "Hvem" and row["comment"] is None            # where the section is first named stands as before
    assert build.notes["guidance"][rc.UDIR.input]["rows_with_a_quote"] == 1 and all(c["passed"] for c in build.checks)


def test_a_quote_that_is_a_part_says_so_from_the_page_and_from_the_copy(tmp_path: Path):
    said = "Skolen skal gi melding om prøven, jf. prøveloven § 1."
    long = said + " Dette gjelder alle skoler i landet og alle prøver." * (LONGEST_PARAGRAPH // 40)
    for n, (text, cut) in enumerate(((said, False), (long, True))):
        whole = page("ansvar", [("Hvem", text)])
        for name, given in (("whole", whole), ("copy", pd.stored_record(whole))):
            [row] = [r for r in with_guidance(tmp_path / f"{n}{name}", [given]).rows("rundskriv_comment") if r["quote"]]
            assert (row["quote"], row["quote_cut"]) == (said, cut)
    assert not rc.NAV.paragraphs and not rc.NAV_STATEMENTS.paragraphs   # their passages are pages and sentences


def stored(tmp_path: Path, change=lambda r: r):
    return with_guidance(tmp_path, [change(pd.stored_record(p)) for p in PAGES])


def test_the_stored_copy_gives_the_same_quotes_and_holds_no_other_text_of_the_page(tmp_path: Path):
    other = "Her står noe om skolens dag som ikke nevner noen bestemmelse i loven."
    pages = [page("ansvar", [("Hvem", other), ("Hvem", "Skolen skal gi melding om prøven, jf. prøveloven § 1 og § 2.")])]
    kept = [pd.stored_record(p) for p in pages]
    assert other not in json.dumps(kept, ensure_ascii=False)
    whole, copy = with_guidance(tmp_path / "whole", pages), with_guidance(tmp_path / "copy", kept)
    assert quotes(whole) == quotes(copy) and {k[1] for k, v in quotes(copy).items() if v[0]} == {S1, S2}


def test_a_copy_from_before_this_has_no_quotes_and_builds(tmp_path: Path):
    build = stored(tmp_path, lambda r: {**r, "passages": [{k: v for k, v in p.items() if k != "quotes"} for p in r["passages"]]})
    assert set(quotes(build).values()) == {(None, None)} and all(c["passed"] for c in build.checks)


def test_the_build_asks_the_rule_again_of_what_the_copy_holds(tmp_path: Path):
    named = "Ta kontakt med Prøve Prøvesen om prøveloven § 1 før fristen."
    build = with_guidance(tmp_path, [{**p, "passages": [{**q, "quotes": [named]} for q in p["passages"]]} for p in map(pd.stored_record, PAGES)])
    assert set(quotes(build).values()) == {(None, None)}


def test_the_copy_keeps_one_quote_for_each_section_a_page_names_and_none_that_names_no_law():
    said = ["Skolen skal gi melding om prøven, jf. prøveloven § 1 første ledd.", "Skolen skal også følge prøveloven § 1 når det gjelder frister.",
            "Klagen avgjøres etter prøveloven § 2 av kommunen selv.", "Det samme gjelder etter § 7 for alle skoler i kommunen."]
    kept = pd.stored_record(page("ansvar", [("Hvem", s) for s in said]))
    assert [p.get("quotes") for p in kept["passages"]] == [[said[0]], None, [said[2]], None]


def test_the_copy_keeps_a_letters_general_sentence_and_nothing_of_the_case(tmp_path: Path):
    general = "Nav-kontoret kan sette vilkår til stønad etter sosialtjenesteloven § 19."
    record = {**PAGES[1], "passages": [{"heading": "Tema", "anchor": None, "text": s} for s in ("Hun har søkt etter sosialtjenesteloven § 18 for barna.", general)]}
    kept = pd.stored_record(record, letters=True)
    assert [p.get("quotes") for p in kept["passages"]] == [None, [general]] and "barna" not in json.dumps(kept)


# --- the page ---------------------------------------------------------------------------------------------------------------

GROUND = ("Teksten er gjengitt fordi forslag og uttalelser fra offentlige organer om loven og hvordan den brukes, er uten opphavsrett (åndsverkloven § 14), og dokumentene er åpne (offentleglova § 7). "
          "Dette er vår lesning av loven, ikke en juridisk vurdering.")


def shown(function: str, quotes: list[tuple[str | None, bool | None]], input: str = "udir_guidance") -> dict:
    letters = input.endswith("statements")
    row = {"input": input, "issuer": "Utdanningsdirektoratet", "document_kind": "Rundskriv", "comment": None, "comment_characters": 0, "link_basis": "cited_in_text", "cited_as": "prøveloven § 1",
           "section_id": S1, "section_number": "1", "section_title": "Prøver", "section_changed_since": None, "last_changed": None if letters else "2026-04-17", "published": "2026-03-11",
           "binding_words": None, "publisher_notice": None, "heading": "Hvem", "chapter_heading": None, "rundskriv_title": "Om prøving", "document_url": SITE, "section_url": SITE}
    rows = [{**row, "id": str(n), "quote": q, "quote_cut": cut, "quote_url": SITE + "#melding" if q else None} for n, (q, cut) in enumerate(quotes)]
    return render(function, {"data": rows, "caveats": [], "caveats_nb": [], "provenance": [{"input": input, "attribution": "Kilde: Udir", "licence": None, "licence_verified": False,
                                                                                             "reuse_basis": PUBLIC_STATEMENTS, "retrieved_at": "2026-12-22"}]})


@needs_node
def test_the_page_shows_the_quote_with_its_source_and_says_the_ground_once():
    said = "Skolen skal gi melding, <b>jf.</b> prøveloven § 1."
    block = shown("commentsBlock", [(said, False), (said, True)])
    whole, part = find(block, "blockquote")
    assert text(whole) == said + "Utdanningsdirektoratet, 17.4.2026" and not find(whole, "b")   # text, never markup
    assert text(part) == "… " + said + " …Utdrag. Utdanningsdirektoratet, 17.4.2026"
    assert [a["attrs"]["href"] for q in (whole, part) for a in find(q, "a")] == [SITE + "#melding"] * 2
    words = text(block)
    assert words.count(GROUND) == 1 and "Kilde: Udir. Lisens er ikke oppgitt. " + GROUND in words
    [fold] = [d for d in find(block, "details") if GROUND in text(d)]
    assert text(find(fold, "summary")[0]) == "Kilde, og hvorfor vi kan gjengi teksten" and "Sitatene er utgiverens egne ord" not in text(fold)
    assert "bare hos utgiveren" not in words and "Ikke validert" in words and "Ikke validert" not in text(whole)


def outside_folds(node) -> str:
    return node if isinstance(node, str) else "" if node["tag"] == "details" else "".join(outside_folds(c) for c in node["children"])


@needs_node
@pytest.mark.parametrize("input", ["udir_guidance", "nav_statements"])
def test_the_day_the_text_was_fetched_is_not_inside_a_fold(input: str):
    """A copy can be weeks old, and the date by a quote is the publisher's own (QA on PR #486)."""
    block = shown("commentsBlock", [(RULE, True)], input)
    assert outside_folds(block).count("Hentet fra utgiveren 22.12.2026.") == 1 == text(block).count("Hentet fra utgiveren")
    assert "Hentet fra utgiveren 22.12.2026." in outside_folds(shown("commentsBlock", [(None, None)], input))


@needs_node
def test_two_sources_fetched_on_two_days_each_have_their_day():
    source = {"licence": None, "licence_verified": False, "reuse_basis": PUBLIC_STATEMENTS}
    said = render("fetchedDays", {"provenance": [{**source, "attribution": "Kilde: Udir", "retrieved_at": "2026-12-22"}, {**source, "attribution": "Kilde: Bufdir", "retrieved_at": "2026-12-20"}]})
    assert said == "Hentet fra utgiveren: Udir 22.12.2026, Bufdir 20.12.2026."


@needs_node
def test_without_a_quote_the_page_has_no_box_and_no_ground():
    block = shown("commentsBlock", [(None, None)])
    assert not find(block, "blockquote") and not find(block, "details") and "Kilde: Udir. Lisens: ikke oppgitt" in text(block) and GROUND not in text(block) and "teksten står bare hos utgiveren" in text(block)
    assert GROUND not in text(shown("commentedSections", [(None, None)]))


@needs_node
def test_a_letters_quote_is_folded_and_a_guides_is_open():
    letters = shown("commentsBlock", [(RULE, True), (None, None)], "nav_statements")
    [sources, fold] = find(letters, "details")
    assert GROUND in text(sources) and text(find(fold, "summary")[0]) == "Vis sitatet fra 11.3.2026" and RULE in text(fold) and "Utdrag. Utdanningsdirektoratet, 11.3.2026" in text(fold)
    [guide] = [q for q in find(shown("commentsBlock", [(RULE, False)]), "li") if find(q, "blockquote")]
    assert not find(guide, "details")


def test_the_page_has_words_for_every_ground():
    core = (Path(__file__).parents[1] / "site" / "portal" / "src" / "core.js").read_text("utf-8")
    assert all(f'  "{basis}": "' in core for basis in REUSE_BASES) and "REUSE_GROUNDS[p.reuse_basis]" in core
