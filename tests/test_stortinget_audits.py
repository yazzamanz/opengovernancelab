"""Riksrevisjonen's findings as Stortinget's recommendations give them (issue #634). No network: the texts are made up in the shape of the real ones."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from stortinget import audits
from stortinget.__main__ import AUDITS_FILE, run_audits
from stortinget.recommendations import NotRead

HOD, OED = "Helse- og omsorgsdepartementet", "Olje- og energidepartementet"


def said(words: str, *items: str) -> dict:
    return {"text": words, "items": list(items)}


def text(*, assessment: str = f"Det er kritikkverdig at {HOD} ikke har fulgt opp.", title: str = "Riksrevisjonens undersøkelse av prøver, Dokument 3:7 (2025–2026)", more: str = "") -> bytes:
    return f"""<Innstilling><Kapittel><Tittel>{title}</Tittel>
      <Seksjon><Tittel>Innledning</Tittel><A>Bakgrunnen er lang.</A></Seksjon>
      <Seksjon><Tittel>Konklusjoner</Tittel><Liste><Pkt><A>Prøvene tar for lang tid.</A></Pkt><Pkt><A>Ingen har over\u00adsikt.</A></Pkt></Liste></Seksjon>
      <Seksjon><Tittel>Overordnet vurdering</Tittel><A>Mye er gjort. {assessment} Resten går bra.</A></Seksjon>
      <Seksjon><Tittel>Anbefalinger</Tittel><A>Riksrevisjonen anbefaler departementet å:</A><Liste><Pkt><A>følge med på ventetiden</A></Pkt></Liste></Seksjon>
      <Seksjon><Tittel>Komiteens merknader</Tittel><A>Komiteen mener det er sterkt kritikkverdig.</A></Seksjon></Kapittel>{more}</Innstilling>""".encode()


def test_only_the_audits_own_words_are_kept_and_not_the_committees():
    found = audits.read(text(), 7, "2025-2026")
    assert found["conclusions"] == ["Prøvene tar for lang tid.", "Ingen har oversikt."]
    assert found["graded_sentences"] == [said(f"Det er kritikkverdig at {HOD} ikke har fulgt opp.")] and found["grades"] == ["kritikkverdig"]
    assert found["grades_of"] == [{"ministry": HOD, "grades": ["kritikkverdig"], "sentences": [0]}]
    assert found["advice"] == [{"kind": "paragraph", "text": "Riksrevisjonen anbefaler departementet å:"}, {"kind": "item", "text": "følge med på ventetiden"}]
    assert (found["ministries"], found["ministries_from"]) == ([HOD], "findings")


def test_the_strongest_grade_is_not_also_the_one_below_it_and_an_old_name_is_todays():
    found = audits.read(text(assessment=f"Det er sterkt kritikkverdig at {OED} ventet."), 7, "2025-2026")
    assert found["grades"] == ["sterkt kritikkverdig"] and found["ministries"] == ["Energidepartementet"]
    assert audits.read(text(assessment="Dette er ikke tilfredsstillende."), 7, "2025-2026")["grades"] == ["ikke tilfredsstillende"]


def test_two_audits_in_one_recommendation_are_kept_apart():
    other = text(title="Riksrevisjonens undersøkelse av veier, Dokument 3:8 (2025–2026)", assessment="Det er sterkt kritikkverdig at Samferdselsdepartementet ventet.").decode()
    both = text(more=other.removeprefix("<Innstilling>").removesuffix("</Innstilling>"))
    assert audits.read(both, 7, "2025-2026")["ministries"] == [HOD]
    assert audits.read(both, 8, "2025-2026")["ministries"] == ["Samferdselsdepartementet"] and audits.read(both, 8, "2025-2026")["grades"] == ["sterkt kritikkverdig"]


def test_an_answer_that_is_not_a_recommendation_is_not_read():
    for body in (b"<html/>", b"no xml"):
        with pytest.raises(NotRead):
            audits.read(body, 7, "2025-2026")


CASES = [{"id": 1, "korttittel": "Prøver", "henvisning": "Dokument 3:7 (2025-2026), Innst. 40 S (2025-2026)"}, {"id": 2, "korttittel": "Venter", "henvisning": "Dokument 3:9 (2025-2026)"},
         {"id": 3, "korttittel": "Samlet rapport", "henvisning": "Dokument 3:2 (2025-2026), Innst. 41 S (2025-2026)"}, {"id": 4, "korttittel": "En lov", "henvisning": "Prop. 1 L (2025-2026)"}]


def source(address: str) -> bytes:
    asked = {k: v[0] for k, v in parse_qs(urlparse(address).query).items()}
    if "publikasjonid" in asked:
        assert asked["publikasjonid"] == "inns-202526-040s"
        return text()
    return json.dumps({"saker_liste": CASES if asked["sesjonid"] == "2025-2026" else []}).encode()


def test_an_audit_the_committee_has_not_finished_and_a_yearly_one_are_listed_without_findings(tmp_path: Path):
    manifest = run_audits(tmp_path, newest=2025, get=source, retrieved_at="2026-12-24T12:00:00Z", pause=0, fewest=3)
    rows = {r["case_id"]: r for r in map(json.loads, (tmp_path / AUDITS_FILE).read_text("utf-8").splitlines())}
    assert manifest["ok"] and (manifest["listed"], manifest["read"], manifest["waiting_for_the_committee"]) == (3, 1, 1) and set(rows) == {1, 2, 3}
    assert rows[1]["read"] and rows[1]["recommendation_url"] and rows[1]["document_url"].endswith("/2025-2026/dok3-202526/dok3-202526-007/")
    assert not any(rows[n][part] for n in (2, 3) for part in ("read", "conclusions", "grades", "advice", "ministries")) and rows[3]["yearly"]


def test_too_few_audits_is_a_failed_run(tmp_path: Path):
    manifest = run_audits(tmp_path, newest=2025, get=source, retrieved_at="2026-12-24T12:00:00Z", pause=0)
    assert not manifest["ok"] and manifest["failures"][0].startswith("too_few_audits_listed")


def test_a_grade_is_given_only_to_the_ministries_the_graded_sentence_names():
    """An audit of three can be sharp on two of them (Dokument 3:5 (2024-2025)); the third is not given their grade."""
    three = [HOD, "Arbeids- og inkluderingsdepartementet", "Kommunal- og distriktsdepartementet"]
    kept = [said(s) for s in (f"Det er sterkt kritikkverdig at {three[0]} og Arbeids- og sosialdepartementet ikke har gjort nok.", f"Det er ikke tilfredsstillende at {HOD} mangler tall.", "Det er kritikkverdig at køen er lang.")]
    given = {g["ministry"]: g["grades"] for g in audits.grades_of(three, ["sterkt kritikkverdig", "kritikkverdig", "ikke tilfredsstillende"], kept)}
    assert given == {three[0]: ["sterkt kritikkverdig", "ikke tilfredsstillende"], three[1]: ["sterkt kritikkverdig"], three[2]: []}, "a former name counts, and a sentence that names nobody gives nobody a grade"
    assert audits.grades_of([HOD], ["kritikkverdig"], [said("Det er kritikkverdig at køen er lang.")]) == [{"ministry": HOD, "grades": ["kritikkverdig"], "sentences": [0]}], "an audit of one ministry is about that one"


def test_stortingets_line_on_where_the_papers_are_is_not_riksrevisjonens_advice():
    body = text().replace("<Liste><Pkt><A>følge med".encode(), "<A>Sakens dokumenter er tilgjengelige på sakssiden på stortinget.no.</A><Liste><Pkt><A>følge med".encode())
    assert b"sakssiden" in body and [a["text"] for a in audits.read(body, 7, "2025-2026")["advice"]] == ["Riksrevisjonen anbefaler departementet å:", "følge med på ventetiden"]


# --- issue #702: whose verdict it is, of whom, and what it is about. The sentences are Stortinget's; the documents around them are not. ---

FD, FIN, DFD = "Forsvarsdepartementet", "Finansdepartementet", "Digitaliserings- og forvaltningsdepartementet"


def assessed(*blocks: str, advice: str = "følge med på ventetiden") -> dict:
    """``blocks`` are the assessment's paragraphs, and with "- " in front the items of a list."""
    inside = "".join(f"<Liste><Pkt><A>{b[2:]}</A></Pkt></Liste>" if b.startswith("- ") else f"<A>{b}</A>" for b in blocks)
    body = text().decode()
    start, end = body.index("<A>Mye er gjort."), body.index("Resten går bra.</A>") + len("Resten går bra.</A>")
    return audits.read((body[:start] + inside + body[end:]).replace("følge med på ventetiden", advice).encode(), 7, "2025-2026")


def test_the_ministrys_or_the_committees_words_give_no_grade():
    speaks = "Departementet understreker at flere av de kritikkverdige forholdene som Riksrevisjonen har pekt på, er avhengig av større moderniseringsprosjekter som det vil ta år å gjennomføre."
    found = assessed(f"Riksrevisjonen merker seg at {FD} samlet sett fortsatt vurderer situasjonen som alvorlig. {speaks}")
    assert (found["grades"], found["graded_sentences"], found["grades_of"]) == ([], [], [{"ministry": FD, "grades": [], "sentences": []}])
    for other in ("Departementet mener at det ikke er kritikkverdig at køen er lang.", f"{FD} viser til at dette er kritikkverdig.", "Komiteen mener det er sterkt kritikkverdig at køen er lang.",
                  "Etter statsrådens syn er køen ikke tilfredsstillende.", "Riksrevisjonen viser til de kritikkverdige forholdene i 2022.",
                  "Selv om Riksrevisjonen vurderer de nevnte forholdene i forvaltningen som ikke tilfredsstillende, er det positivt at Utenriksdepartementet har greid å gi støtte."):
        assert audits.given(other) == [], other
    assert audits.given("Riksrevisjonen vurderer forholdene som sterkt kritikkverdige.") == ["sterkt kritikkverdig"]
    assert audits.given(f"Det er kritikkverdig at {FD} mener at alt er bra.") == ["kritikkverdig"], "the ministry is what the criticism is of"


def test_a_sentence_that_points_back_stands_with_what_it_points_to():
    before = [f"DIO har hatt krevende rammebetingelser, blant annet fordi {DFD} og {FD} ikke sikret at viktige etableringsaktiviteter ble ferdigstilt til oppstart.", "Dette har medført at viktige oppgaver har blitt nedprioritert."]
    found = assessed("Etter Riksrevisjonens vurdering har ikke sikkerhet vært tilstrekkelig håndtert i programmet. Dette er kritikkverdig.", " ".join([*before, "Riksrevisjonen mener dette er ikke tilfredsstillende."]))
    assert [p["text"] for p in found["graded_sentences"]] == ["Etter Riksrevisjonens vurdering har ikke sikkerhet vært tilstrekkelig håndtert i programmet. Dette er kritikkverdig.", " ".join([*before, "Riksrevisjonen mener dette er ikke tilfredsstillende."])]
    assert found["grades_of"] == [{"ministry": m, "grades": ["ikke tilfredsstillende"], "sentences": [1]} for m in (DFD, FD)], "the first names neither of them"
    alone = assessed("Noe annet.", f"{HOD} har ikke sørget for hjelpen.", "Dette er kritikkverdig.")
    assert alone["graded_sentences"] == [said(f"{HOD} har ikke sørget for hjelpen. Dette er kritikkverdig.")], "the paragraph before it, when it is a paragraph of its own"
    assert assessed("Dette er kritikkverdig.")["graded_sentences"] == [], "nothing to stand with: not used"


def test_a_sentence_takes_the_ministry_its_paragraph_has_named():
    found = assessed(f"{DFD} og {FIN} har et særlig ansvar.", "Riksrevisjonen finner mangler i virkemidlene. Samlet sett vurderer Riksrevisjonen dette som ikke tilfredsstillende.",
                     "Kommunal- og distriktsdepartementet skal bidra til at styringen er samordnet. Det er ikke tilfredsstillende at det mangler en mekanisme.")
    assert {g["ministry"]: g["sentences"] for g in found["grades_of"]} == {DFD: [], FIN: [], "Kommunal- og distriktsdepartementet": [1]}, "a name in another paragraph is not enough"
    assert found["graded_sentences"][1]["text"].startswith("Kommunal- og distriktsdepartementet skal")


def test_a_sentence_that_leads_a_list_has_the_list_and_a_bare_grade_is_no_sentence():
    found = assessed("Kritikkverdig", "Det er kritikkverdig at", f"- {HOD} ikke har planlagt", "- ingen har oversikt", "Resten går bra.")
    assert found["graded_sentences"] == [said("Det er kritikkverdig at", f"{HOD} ikke har planlagt", "ingen har oversikt")] and found["grades"] == ["kritikkverdig"]
    assert assessed(f"{HOD} har mye å gjøre.", "Det er kritikkverdig at")["graded_sentences"] == [], "a list that is not there"
    heading = audits.read(text(assessment=f"{HOD} har mye å gjøre.").replace(b"Overordnet vurdering", "Overordnet vurdering: Ikke tilfredsstillende".encode()), 7, "2025-2026")
    assert heading["graded_sentences"] == [said("Overordnet vurdering: Ikke tilfredsstillende")] and heading["grades"] == ["ikke tilfredsstillende"]


def test_criticism_of_the_ministries_is_not_given_to_the_one_the_advice_names():
    found = assessed("Det er kritikkverdig at departementene ikke har hatt tilstrekkelig styring.", "Riksrevisjonen mener det er kritikkverdig at Medietilsynet har inngått en låneavtale i strid med regelverket.",
                     advice=f"{FIN} klargjør hva som kan dekkes over husleie")
    assert found["ministries"] == [FIN] and found["grades"] == ["kritikkverdig"] and found["grades_of"] == [{"ministry": FIN, "grades": [], "sentences": []}]


def test_what_a_follow_up_retells_of_the_first_audit_is_not_what_it_found():
    earlier = "<Seksjon><Tittel>Opprinnelig undersøkelse om prøver</Tittel><Seksjon><Tittel>Riksrevisjonens konklusjoner og anbefalinger</Tittel><Liste><Pkt><A>Funnet i 2022.</A></Pkt></Liste></Seksjon></Seksjon>"
    body = text().decode().replace("<Seksjon><Tittel>Anbefalinger", earlier + "<Seksjon><Tittel>Anbefalinger", 1).encode()
    assert audits.read(body, 7, "2025-2026")["conclusions"] == ["Prøvene tar for lang tid.", "Ingen har oversikt."]


@pytest.mark.parametrize("after", ["Særmerknad fra medlemmet Prøve:", "Medlemmet Per Prøve har følgende merknad i kollegiemøte 1. februar 2025", "Statsrådens svar av 1. mai 2025 til Riksrevisjonen er vedlagt Riksrevisjonens dokument.",
                                   "Dokument 3:7 (2025−2026) Riksrevisjonen si undersøking vart sendt til statsråden til fråsegn. Svaret frå statsråden følgjer i vedlegg 2.", "Riksrevisjonen har ingen fleire merknader i saka."])
def test_a_members_own_remark_and_the_lines_on_the_answer_are_not_riksrevisjonens(after: str):
    """They stand last under the same heading as the advice, and the remark carries the member's name."""
    advice = "<Tittel>Anbefalinger</Tittel><A>Riksrevisjonen anbefaler departementet å:</A><Liste><Pkt><A>følge med på ventetiden</A></Pkt></Liste>"
    body = text().decode()
    assert advice in body
    found = audits.read(body.replace(advice, advice + f"<A>{after}</A><A>I tillegg bør det rettes en anbefaling til.</A><Liste><Pkt><A>og et punkt</A></Pkt></Liste>").encode(), 7, "2025-2026")
    assert found == audits.read(text(), 7, "2025-2026")


def test_advice_that_speaks_of_what_is_sent_or_has_no_advice_is_kept():
    for words in ("Riksrevisjonen har ingen anbefalinger.", "Riksrevisjonen anbefaler at saken er lagt fram for Stortinget før jul."):
        assert [a["text"] for a in audits.read(text().replace("Riksrevisjonen anbefaler departementet å:".encode(), words.encode()), 7, "2025-2026")["advice"]] == [words, "følge med på ventetiden"]


def test_the_ministers_answer_under_a_heading_inside_the_conclusions_is_not_a_conclusion():
    inside = "<Seksjon><Tittel>Konklusjoner og anbefalinger</Tittel><A>Systemet svikter.</A><Seksjon><Tittel>Statsrådens svar</Tittel><A>Statsråden er enig.</A></Seksjon><Seksjon><Tittel>Riksrevisjonens uttalelse til statsrådens svar</Tittel><A>Ingen merknad.</A></Seksjon></Seksjon>"
    body = text().decode()
    start, end = body.index("<Seksjon><Tittel>Konklusjoner"), body.index("<Seksjon><Tittel>Overordnet")
    assert audits.read((body[:start] + inside + body[end:]).encode(), 7, "2025-2026")["conclusions"] == ["Systemet svikter."]


def test_a_grade_riksrevisjonen_gives_after_conceding_what_the_ministry_says_counts():
    """Issue #709: the sentence is Riksrevisjonen's own, whoever its first clause quotes."""
    for words in (f"Selv om {HOD} viser til at køen er kortere, mener Riksrevisjonen at det er kritikkverdig.",
                  "Sjølv om departementet viser til tiltaka, meiner Riksrevisjonen at det er kritikkverdig."):
        assert audits.given(words) == ["kritikkverdig"], words
    assert audits.given("Selv om departementet mener det er kritikkverdig, går arbeidet sakte.") == []


def test_the_plural_of_a_grade_counts_when_it_is_said_of_what_stands_before():
    assert audits.given("Manglene er kritikkverdige og må rettes.") == ["kritikkverdig"]
    assert audits.given("Manglene er sterkt kritikkverdige og må rettes.") == ["sterkt kritikkverdig"]
    assert audits.given("Riksrevisjonen viser til de kritikkverdige og alvorlige forholdene.") == []


FIN, DFD = "Finansdepartementet", "Digitaliserings- og forvaltningsdepartementet"
KDD = "Kommunal- og distriktsdepartementet"


def several(assessment: str, heading: str = "Overordnet vurdering: Ikke tilfredsstillende", background: str = "") -> dict:
    body = f"""<Innstilling><Kapittel><Tittel>Riksrevisjonens undersøkelse av ressursbruk, Dokument 3:15 (2025–2026)</Tittel>
      <Seksjon><Tittel>Bakgrunn</Tittel><A>{background}</A></Seksjon>
      <Seksjon><Tittel>Overordnet vurdering</Tittel></Seksjon><Seksjon><Tittel>{heading}</Tittel>{assessment}</Seksjon></Kapittel></Innstilling>""".encode()
    return audits.read(body, 15, "2025-2026")


def test_the_overall_grade_is_the_audits_and_a_ministry_has_it_only_with_the_sentence_that_names_it_responsible():
    """Issue #709, Dokument 3:15 (2025–2026): «Samlet sett vurderer Riksrevisjonen dette som ikke tilfredsstillende.» names no ministry."""
    responsible = f"{DFD} og {FIN} har et særlig ansvar for virkemidlene."
    found = several(f"<A>{responsible}</A><A>Informasjon mangler. Samlet sett vurderer Riksrevisjonen dette som ikke tilfredsstillende.</A>"
                    f"<A>{KDD} skal bidra til samordning. Det er ikke tilfredsstillende at det mangler en mekanisme.</A>")
    assert found["overall"]["grade"] == "ikke tilfredsstillende" and found["overall"]["sentences"] == [0]
    assert found["overall"]["responsible"] == [{"ministry": DFD, "sentence": responsible}, {"ministry": FIN, "sentence": responsible}]


def test_a_ministry_is_named_responsible_only_by_a_sentence_that_says_so():
    sentence = f"{HOD} har det overordnede ansvaret for politikken."
    assert several("<A>Køen er lang. Samlet sett er dette kritikkverdig.</A>", "Overordnet vurdering", sentence)["overall"] == {"grade": "kritikkverdig", "sentences": [0], "responsible": []}, "the audit names no ministry outside the background"
    for words, named in ((sentence, True), (f"{HOD} har ikke tatt ansvaret.", False), (f"Har {HOD} et ansvar?", False), (f"{HOD} skal bidra til samordning.", False)):
        found = several(f"<A>Det er ikke tilfredsstillende at {HOD} venter.</A>", background=words)
        assert (HOD in [r["ministry"] for r in found["overall"]["responsible"]]) is named, words


def test_an_audit_without_an_overall_grade_is_given_none():
    assert several("<A>Det er kritikkverdig at køen er lang.</A>", "Overordnet vurdering")["overall"] is None
    of_two = f"<A>Riksrevisjonen mener det samlet sett er kritikkverdig at {HOD} venter.</A>"
    assert several(of_two, "Overordnet vurdering")["overall"]["responsible"] == [{"ministry": HOD, "sentence": f"Riksrevisjonen mener det samlet sett er kritikkverdig at {HOD} venter."}]


POL, SD = "Justis- og beredskapsdepartementet", "Samferdselsdepartementet"


@pytest.mark.parametrize("ministry, sentence", [   # issue #709, QA: the four sentences as the committee's recommendations have them
    (HOD, f"{HOD} har det overordnede ansvaret for at befolkningen får gode og likeverdige helse- og omsorgstjenester."),
    (POL, f"{POL} har ansvar for etatsstyringen av politiet."),
    (POL, f"{POL} har det faglige, budsjettmessige og administrative ansvaret for PST."),
    (SD, f"{SD} har som sektormyndighet og eier et overordnet ansvar for å sørge for at Entur har rammer."),
])
def test_the_elaboration_of_the_conclusions_can_say_who_is_responsible(ministry: str, sentence: str):
    body = f"""<Innstilling><Kapittel><Tittel>Riksrevisjonens undersøkelse, Dokument 3:12 (2023–2024)</Tittel>
      <Seksjon><Tittel>Sammendrag</Tittel><Seksjon><Tittel>Utdyping av konklusjoner</Tittel><Seksjon><Tittel>Styringen er svak</Tittel><A>{sentence}</A></Seksjon></Seksjon></Seksjon>
      <Seksjon><Tittel>Overordnet vurdering: Kritikkverdig</Tittel><A>Det er kritikkverdig at {ministry} venter.</A></Seksjon></Kapittel></Innstilling>""".encode()
    found = audits.read(body, 12, "2023-2024")
    assert found["overall"]["responsible"] == [{"ministry": ministry, "sentence": sentence}]
    assert found["conclusions"] == [] and len(found["graded_sentences"]) == 1, "the elaboration is read for responsibility only"


def test_what_the_committee_and_the_minister_say_of_responsibility_is_not_the_audits():
    for heading in ("Komiteens merknader", "Statsrådens svar", "Opprinnelig undersøkelse"):
        body = f"""<Innstilling><Kapittel><Tittel>Riksrevisjonens undersøkelse, Dokument 3:12 (2023–2024)</Tittel>
          <Seksjon><Tittel>{heading}</Tittel><Seksjon><Tittel>Utdyping av konklusjoner</Tittel><A>{HOD} har ansvaret for dette.</A></Seksjon></Seksjon>
          <Seksjon><Tittel>Overordnet vurdering: Kritikkverdig</Tittel><A>Det er kritikkverdig at {HOD} venter.</A></Seksjon></Kapittel></Innstilling>""".encode()
        assert audits.read(body, 12, "2023-2024")["overall"]["responsible"] == [], heading
