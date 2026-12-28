"""What an act says takes effect "straks", from Norsk Lovtidend to the row of the changed section (issue #1089)."""

from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path

import pytest
from lovtidend import atonce
from lovtidend.__main__ import run_repeals
from ogl_publish.steps.changedsections import said_at_once

# Lov 19. juni 2026 nr. 35, part II, word for word from Lovdata's open pack lovtidend-avd1-2026.
BARNEVERN = ["Loven gjelder fra den tiden Kongen bestemmer. De enkelte bestemmelsene kan settes i kraft til ulik tid.",
             "Endringene i barnevernsloven § 1-2, § 5-1 første ledd bokstav e, § 12-3, § 13-4, § 14-16 og § 14-23 trer i kraft straks.",
             "Departementet kan gi overgangsbestemmelser. Ny § 14-26 gjelder kontroll av vedtak som treffes etter ikrafttredelsestidspunktet."]


def test_the_sections_an_act_names_are_read_and_the_sentence_is_kept_word_for_word():
    assert atonce.said_in(BARNEVERN) == [{"words": BARNEVERN[1], "law": "barnevernsloven", "sections": ["1-2", "5-1", "12-3", "13-4", "14-16", "14-23"]}]


@pytest.mark.parametrize("words", ["Loven trer i kraft straks.", "Forskriften trer i kraft straks", "Endringene trer i kraft straks.", "Denne forskrift trer i kraft straks og gjelder til og med 31. desember 2021.", "Lova tek til å gjelde straks.",
                                   "Endringane blir sette i verk straks.", "Vedtaket trer i kraft straks med virkning for inntektsåret 2022."])
def test_an_act_that_says_it_of_the_whole_of_itself(words):
    assert atonce.said_in(["§ 2 skal lyde:", words]) == [{"words": words.rstrip(".") + ".", "law": None, "sections": None}]


@pytest.mark.parametrize("blocks", [
    ["Forskriften trer i kraft straks, med unntak for § 3 og § 24, som trer i kraft fra den tid Miljødirektoratet bestemmer."],
    ["Forskriften trer i kraft straks, men § 3 trer i kraft 1. juli 2026."],
    ["Loven trer i kraft straks. Endringen i § 4 trer i kraft 1. juli 2026."],
    ["Endringene under I trer i kraft straks."],
    ["Endringene i §§ 3 til 7 trer i kraft straks."],
    ["Endringene i lov A § 3 og lov B § 4 trer i kraft straks."],
    ["§ 2 trer i kraft straks."],   # it can be the act's own § 2
    ["Loven trer ikke i kraft straks."],
    # Lov 30. juni 2006 nr. 53, word for word: the section it names is the one that does not take effect at once (QA on PR 1144).
    ["Alle endringane med unnatak av endringa i straffeprosesslova § 102 tek til å gjelde straks. Endringa i straffeprosesslova § 102 gjeld frå det tidspunktet Kongen fastset."],
    ["Alle endringane med unnatak av endringa i straffeprosesslova § 102 tek til å gjelde straks."],
    ["Alle endringene med unntak av endringen i straffeprosessloven § 102 trer i kraft straks."],
    ["Endringene i barnevernsloven og barnelova § 3 trer i kraft straks."],
    ["Endringene i § 3 unntatt annet ledd trer i kraft straks."],
    ["Forskriften trer i kraft straks med virkning fra 1. januar 2020, med unntak av bestemmelsen om gebyr."],
    ["Forskriften trer i kraft straks og gjelder til den dagen departementet bestemmer."],
    ["Forskriften trer i kraft straks og gjelder § 3 fra 1. juli 2020."],
    ["Endringene i § 3 trer i kraft straks og gjelder § 4 fra 1. juli 2020."],
    ["Endringen i § 3 om gebyr og vedlegg 2 trer i kraft straks."],
    ["Loven trer i kraft straks.", "Forskriften trer i kraft straks."],
    ["Endringen i § 2-8 sjette ledd trer i kraft straks. Endringen i § 2-8 sjuende ledd trer i kraft 1. juli 2016."],
    ["Rederiet skal straks varsle politiet om vilkår som trer i kraft."],
    ["Loven trer i kraft 1. januar 2027."],
])
def test_where_the_words_leave_a_doubt_nothing_is_read(blocks):
    assert atonce.said_in(blocks) == []


ANOTHER_DAY = [
    # Forskrift 23. august 2023 nr. 1353, forskrift 13. oktober 2016 nr. 1210 and forskrift 13. desember 2007 nr. 1800 (QA on PR 1144, fourth round)
    "De endringsrettsakter til listen over rettsakter i forordning (EU) 2018/858 vedlegg II med senere endringer, som framgår av kolonne 3 i tabellen nedenfor, gjelder som norsk rett (tabellens systematikk blir først bindende fra desember 2024).",
    "Norske fartøys fiske etter øyepål i EU-sonen i ICES' statistikkområde IV stoppes med virkning fra og med klokken 12.00 lørdag 15. oktober 2016.",
    "Kjøpt kvote gis virkning fra og med kvoteåret 2008.",
    "Tabellen er bindende fra nyttår.", "Tabellen brukes først fra desember 2024.",   # one for each half of what the first of them says
    "Endringen av § 4 gjelder likevel fra 1. januar 2010.",   # lov 11. desember 2009 nr. 116
    "Endringen av § 8-8 gjelder likevel fra 1. januar 2011.",   # lov 11. desember 2009 nr. 129
    # forskrift 24. oktober 2003 nr. 1259
    "For arrangører som allerede har stilt garanti for 2003, gjelder endringene i beregningsgrunnlaget som innebærer en høyere garanti etter § 5 eller større innbetaling til fondet etter § 6, først fra 1. januar 2004.",
    "For reaksjonsfarlig stoff gjelder denne forskriften fra 1. oktober 2009.",   # forskrift 1. september 2009 nr. 1142
    "Plikten etter § 3 første punktum gjelder først for informasjon for første halvår 2004.",   # forskrift 19. desember 2003 nr. 1664
    "Denne forskriften gjelder fra vedtaksdato til 1. februar 2021.", "Kapittel 3 gjelder bare fra søknaden er mottatt.", "Endringa i § 4 gjeld berre frå vedtaket er gjort.",
    "Kapittel 3 skal gjelde fra 1. januar 2010.", "Kapittel 3 anvendes fra 1. januar 2010.", "Kapittel 3 får virkning fra den tid departementet bestemmer.", "Kapittel 3 får verknad frå same tid som lova.",
    "Kapittel 3 iverksettes fra 1. januar 2010.", "Kapittel 3 er gjeldende fra kunngjøringen.", "Kapittel 3 gis tidligst virkning når loven er kunngjort, og gjelder tidligst etter ett år.",
    "Kapittel 3 får verknad frå tida etter jul.", "Kapittel 3 får virkning fra den tiden loven virker.", "Kapittel 3 får virkning fra samme dato som forskriften.",
    "Kapittel 3 kan gjelde likevel fra søknaden er mottatt.", "Kapittel 3 gjeld fyrst neste år.", "Kapittel 3 skal gjelde først neste år.", "Kapittel 3 får virkning tidligst neste år.", "Kapittel 3 får verknad tidlegast neste år.",
    "Når loven trer i kraft, fastsetter Kongen når § 4 skal gjelde.", "Når lova tek til å gjelde, avgjer Kongen resten.", "Når loven trer i kraft, venter § 4 til senere.", "Når lova tek til å gjelde, ventar § 4 til seinare.",
    "Kapittel 3 blir sett i verk seinare.", "Kapittel 3 tek til å gjelde seinare.", "Ikrafttredelsen av kapittel 3 bestemmes av Kongen.",
    "Når departementet bestemmer det, trer kapittel 3 i kraft.", "Når loven trer i kraft, bestemmer Kongen når § 4 skal gjelde.",
    # Lov 2. desember 2016 nr. 85 and forskrift 9. desember 2016 nr. 1563 (QA on PR 1144, third round)
    "§ 4-13 nr. 2 skal likevel bare ha virkning for regnskapsår som begynner 1. januar 2017 eller senere.", "§ 6 skal likevel bare ha virkning for regnskapsår som begynner 1. januar 2017 eller senere.",
    "Når anlegget er ferdig, trer kapittel 3 i kraft.", "§ 4-13 skal likevel ha virkning for nye saker.", "Samtidig tek § 5 ikkje til å gjelde.", "§ 5 gjelder ikke før 1. januar 2027.", "Når loven trer i kraft, gjelder § 5 fra 1. januar 2027.", "Samtidig trer § 5 ikke i kraft.", "Fra samme tid trer § 5 i kraft, unntatt tredje ledd.", "§ 5 settes i kraft av Kongen.",
    "Ikrafttredelse av § 5 skjer senere.",   # a sentence it does not know, beside the one it reads
]
# Not about a day by their words alone, so they count only beside the sentence on the whole act.
UNKNOWN_BESIDE = [
    "Samtidig med loven kommer nye regler fra 1. januar 2027.",
    "For § 5 er det satt en egen dag.",
    "Kapittel 3 er unntatt.",
    "Med unntak av kapittel 3.",
    "Kapittel 3 er unnateke.",
]


@pytest.mark.parametrize("other", ANOTHER_DAY + UNKNOWN_BESIDE)
def test_an_act_that_says_another_day_too_is_not_read_as_a_whole(other):
    """QA on PR 1144: the first two and the third were read as acts that take effect at once as a whole."""
    assert atonce.said_in([f"Endringsloven trer i kraft straks. {other}"]) == []


@pytest.mark.parametrize("other", ANOTHER_DAY)
def test_another_day_counts_in_an_earlier_paragraph_too(other):
    assert atonce.said_in([other, "Departementet kan gi forskrift.", "Endringsloven trer i kraft straks."]) == []


@pytest.mark.parametrize("other", ["§ 4 er unntatt.", "Unntak gjelder § 4.", "Med unnatak av § 4.", "§ 4 er unnateke."])
def test_a_section_that_is_taken_out_beside_the_sentence_is_left_out(other):
    assert atonce.said_in([f"Endringene i § 3 og § 4 trer i kraft straks. {other}"])[0]["sections"] == ["3"]


@pytest.mark.parametrize("tail", ["unntatt eldre saker", "med unntak av eldre saker", "med unnatak av eldre saker", "unnateke eldre saker", "bortsett fra eldre saker", "utanom eldre saker", "men ikke eldre saker", "men eldre saker venter",
                                  "mens eldre saker venter", "ikke eldre saker", "ikkje eldre saker", "§ 3", "kapittel 3", "kap. 3", "del II", "til resten trer i kraft", "til resten blir satt i verk", "til Kongen bestemmer noe annet", "til den dagen Kongen fastsetter"])
def test_each_word_that_takes_something_out_of_straks_leaves_the_sentence_unread(tail):
    assert atonce.said_in([f"Forskriften trer i kraft straks og gjelder {tail}."]) == []
    assert atonce.said_in([f"Endringene i § 7 trer i kraft straks og gjelder {tail}."]) == []


@pytest.mark.parametrize("before", [
    "Endringene gjelder likevel bare ved inndriving av krav som forfaller 1. mars 2002 eller senere",   # forskrift 22. februar 2002 nr. 180
    "Endringene gjelder for regnskapsår som starter 1. januar 2026 eller senere, med unntak av loven del I § 2-4 tredje ledd.",   # forskrift 18. desember 2026 nr. 3070, shortened
    "(2) Endringane får verknad for saker som er sende inn etter jul.", "Øvrige endringer har virkning for nye saker.", "Denne forskriften gjelder saker fra og etter året 2020.", "Loven her får virkning når Kongen bestemmer.",
    "Bestemmelsen skal gjelde for kontrakter som sies opp 1. oktober 2009 eller senere.",
])
def test_a_sentence_about_the_changes_themselves_counts_wherever_it_stands(before):
    assert atonce.said_in([before, "Departementet kan gi forskrift.", "Endringene trer i kraft straks."]) == []


@pytest.mark.parametrize("after", ["Kapittel 3 er unntatt.", "§ 5 venter likevel.", "Kapittel 3 kommer senere.", "Dette gjelder bare nye saker.", "Dette gjelder nye saker.", "Kapittel 3 kommer bare til nye saker.", "Først skal § 5 prøves.", "§ 5 får ingen virkning ennå.", "Anvendelsen av § 5 er utsatt.", "Kapittel 3 kommer senest til jul.", "Kapittel 3 kjem seinare.", "Kapittel 3 kjem seinast til jul."])
def test_a_word_of_doubt_in_a_later_paragraph_leaves_the_act_unread(after):
    assert atonce.said_in(["Loven trer i kraft straks.", "Departementet kan gi overgangsregler.", after]) == []


@pytest.mark.parametrize("beside", ["Samtidig oppheves forskrift 23. juni 2020 nr. 1280 om unntak fra en plikt.", "Fra samme dag oppheves forskrift 30. januar 2004 nr. 239 om avgifter.", "Forskriften gjelder til 31. desember 2020.",
                                    "Loven opphører å gjelde når kjennelsen er avsagt.", "Forskriften oppheves 1. januar 2010.", "Departementet kan gi overgangsbestemmelser.", "Frå same tidspunkt blir forskrift 5. mai 2006 nr. 485 oppheva."])
def test_what_is_known_to_say_nothing_against_it_may_stand_beside_the_sentence(beside):
    assert [s["words"] for s in atonce.said_in([f"Forskriften trer i kraft straks. {beside}"])] == ["Forskriften trer i kraft straks."]


def test_words_that_are_not_about_a_day_do_not_stand_in_the_way():
    # Forskrift 29. august 2025 nr. 1755: "i kraft av" in the text, and "ikke" in the same sentence.
    text = "når vederlaget fastsettes, kan det tas hensyn til opplysninger som innehas av støttegiveren i kraft av at denne er del av samme konsern, og som markedet ikke har tilgang til, og"
    assert len(atonce.said_in([text, "Forskriften trer i kraft straks."])) == 1
    # Forskrift 23. januar 2015 nr. 56: its title names the section too.
    assert atonce.said_in(["Ikraftsetting av lovendring i yrkestransportloven § 7", "Endringen i § 7 trer i kraft straks."])[0]["sections"] == ["7"]


def test_a_section_with_a_letter_is_the_same_however_it_is_written():
    assert atonce.said_in(["Endringene i § 5 a og § 6 trer i kraft straks.", "Endringen i § 5a annet ledd trer i kraft 1. juli 2016."])[0]["sections"] == ["6"]


def test_what_hangs_on_the_day_of_the_act_is_no_other_day():
    assert [s["words"] for s in atonce.said_in(["Loven trer i kraft straks.", "Når loven trer i kraft, oppheves lov 1. juni 1990 nr. 2.", "Samtidig med at loven trer i kraft, endres navnet.", "Fra samme tid som loven trer i kraft, endres navnet.", "Frå same tid som lova tek til å gjelde, blir namnet endra.",
                                                         "Når forskriften trer i kraft, endres navnet.", "Når endringene trer i kraft, endres navnet.", "Når vedtaket trer i kraft, endres navnet.", "Når lova tek til å gjelde, blir namnet endra.", "Når lova tar til å gjelde, blir namnet endra."])] == ["Loven trer i kraft straks."]


def test_a_section_with_another_day_too_is_left_out_and_the_others_are_kept():
    (said,) = atonce.said_in(["Endringene i § 2-8 sjette ledd og § 3 trer i kraft straks.", "Endringen i § 2-8 sjuende ledd trer i kraft 1. juli 2016."])
    assert said["sections"] == ["3"]


@pytest.mark.parametrize("law", ["barnevernsloven", "plan- og bygningsloven", "helse- og omsorgstjenesteloven", "straffeprosesslova"])
def test_the_name_of_one_law_is_read(law):
    assert atonce.said_in([f"Endringen i {law} § 3 trer i kraft straks."])[0]["law"] == law


def test_a_sentence_that_names_no_law_is_kept_only_when_the_act_changes_one_document():
    """Lov 23. oktober 2020 nr. 117 changes more than one law and says "Endringen i § 13 annet ledd trer i kraft straks." (QA on PR 1144)."""
    def read(*changes: str) -> list:
        listed = "".join(f"<li>{c}</li>" for c in changes)
        return atonce.read_act("law:2020-10-23-117", "2020-10-23", f'<dd class="changesToDocuments"><ul>{listed}</ul></dd><main><p>Endringen i § 13 annet ledd trer i kraft straks.</p></main>')["at_once"]
    assert len(read("lov/2020-06-12-62")) == 1 and read("lov/2020-06-12-62", "lov/2020-06-23-99") == read() == []


@pytest.mark.parametrize(("listed", "numbers"), [("§§ 3, 4 og 5 a", ["3", "4", "5a"]), ("§ 10 a første ledd og § 11", ["10a", "11"]), ("§ 3-2 nytt fjerde punktum", ["3-2"])])
def test_the_ways_a_list_of_sections_is_written(listed, numbers):
    assert atonce.said_in([f"Endringene i {listed} trer i kraft straks."])[0]["sections"] == numbers


def test_a_sentence_is_used_only_for_the_section_and_the_law_it_names():
    said = {"at_once": atonce.said_in(BARNEVERN)}
    name = ("Lov om barnevern (barnevernsloven)", "Barnevernsloven – bvl")
    assert said_at_once(said, "13-4", name, only_document=False) == said_at_once(said, "§ 5-1", name, False) == BARNEVERN[1]
    assert said_at_once(said, "3-2", name, True) is None and said_at_once(said, "13-4", ("Lov om barn (barnelova)", "Barnelova"), True) is None
    unnamed = {"at_once": atonce.said_in(["Endringen i § 13 trer i kraft straks."])}
    assert said_at_once(unnamed, "13", ("X", None), only_document=True) and said_at_once(unnamed, "13", ("X", None), only_document=False) is None


def _file(legacy: str, announced: str, body: str) -> bytes:
    return (f'<html><body><header><dl><dd class="legacyID">{legacy}</dd><dd class="dateOfPublication">{announced}</dd></dl></header>'
            f"<main>{''.join(f'<p>{b}</p>' for b in body)}</main></body></html>").encode()


def test_every_act_of_the_packs_has_a_record_and_two_files_that_disagree_give_none(tmp_path: Path):
    pack = tmp_path / "lovtidend-avd1-2026.tar.bz2"
    files = {"nl-1.xml": _file("LOV-2026-06-19-35", "2026-06-19 12:05", BARNEVERN), "sf-2.xml": _file("FOR-2026-06-20-1", "2026-06-23 14:10", ["Forskrift 6. januar 1990 nr. 7 om ting oppheves."]),
             "sf-3.xml": _file("FOR-2026-06-21-2", "2026-06-23 14:10", ["Forskriften trer i kraft straks."]), "sf-4.xml": _file("FOR-2026-06-21-2", "2026-06-24 14:10", ["Noe annet."])}
    with tarfile.open(pack, "w:bz2") as archive:
        for name, data in files.items():
            info = tarfile.TarInfo(f"lti/2026/{name}")
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    manifest = run_repeals(tmp_path / "out", [pack], "2026-12-28T00:00:00Z")
    assert (manifest["repeals"], manifest["announcements"], manifest["acts_that_say_at_once"]) == (1, 3, 1)
    rows = {r["act"]: r for r in map(json.loads, (tmp_path / "out" / "announcements.jsonl").read_text("utf-8").splitlines())}
    assert (rows["law:2026-06-19-35"]["announced"], len(rows["law:2026-06-19-35"]["at_once"])) == ("2026-06-19", 1)
    assert (rows["forskrift:2026-06-20-1"]["announced"], rows["forskrift:2026-06-20-1"]["at_once"]) == ("2026-06-23", [])
    assert (rows["forskrift:2026-06-21-2"]["announced"], rows["forskrift:2026-06-21-2"]["at_once"]) == (None, [])
