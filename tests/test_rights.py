"""The reader that marks sections whose words give someone a right (issue #92). Invented law text."""

from ogl_ontology.duties.rights import names_a_kommune, right_statements, rights


def forms(text):
    return [(s["words"], s["form"]) for s in right_statements(text)]


def test_the_words_of_a_right():
    assert forms("Barnet har rett til plass.") == [("har rett til", "has_a_right")]
    assert forms("Den som trenger det, har krav på stønad.") == [("har krav på", "has_a_right")]
    assert forms("Eleven har også rett til skyss.") == [("har også rett til", "has_a_right")]
    assert forms("Deltakaren har rett og plikt til opplæring.") == [("har rett og plikt til", "has_a_right")]
    assert forms("Rett til program forutsetter en vurdering.") == [("Rett til", "names_a_right")]
    assert forms("Retten til plass gjelder fra august.") == [("Retten til", "names_a_right")]


def test_a_denial_is_its_own_form():
    assert forms("Den som avbryter, har ikke rett til stønad.") == [("har ikke rett til", "denies_a_right")]
    assert forms("Eleven har ikkje krav på skyss.") == [("har ikkje krav på", "denies_a_right")]


def test_no_words_of_a_right():
    for text in ("Kommunen skal sørge for et tilbud.", "Retten kan oppnevne en sakkyndig.", "Kravet må settes fram skriftlig."):
        assert right_statements(text) == [], text


def test_kommune_is_the_word_and_not_kommunikasjon():
    assert names_a_kommune("bosatt i kommunen") and names_a_kommune("kommunale tjenester") and names_a_kommune("Fylkeskommunar")
    assert not names_a_kommune("elektronisk kommunikasjon") and not names_a_kommune("kommunestyret")


def node(type_, id_, **fields):
    return {"type": type_, "id": id_, **fields}


def law(number, title):
    return node("law", f"law:{number}", title=title, dokid=f"NL/lov/{number}")


def section(number, key, title, text):
    return [node("section", f"section:{number}:{key}", law_id=f"law:{number}", number=key, title=title, status="in_force"),
            node("paragraph", f"p:{number}:{key}", section_id=f"section:{number}:{key}", ordinal=1, kind="ledd", text=text)]


GRAPH = [
    law("2001-01-01-1", "Lov om oppdiktede kommunale tjenester"), law("2002-02-02-2", "Lov om oppdiktet arbeidsliv"), law("2003-03-03-3", "Lov om oppdiktet arv"),
    *section("2001-01-01-1", "1", "§ 1. Ansvar", "Kommunen skal sørge for tjenester etter loven."),
    *section("2001-01-01-1", "1a", "§ 1a. Plan", "Kommunen skal ha en plan."),
    *section("2001-01-01-1", "1b", "§ 1b. Tilsyn", "Kommunen skal føre tilsyn."),
    *section("2003-03-03-3", "1", "§ 1. Varsel", "Kommunen skal varsles. Ved tvil skal kommunen avgjøre."),
    *section("2003-03-03-3", "2", "§ 2. Arv", "Ektefellen har rett til arv."),
    *section("2001-01-01-1", "2", "§ 2. Stønad", "Den som ikke kan sørge for seg selv, har krav på stønad."),
    *section("2001-01-01-1", "3", "§ 3. Rett til program", "Programmet gjelder for personer mellom 18 og 67 år."),
    *section("2001-01-01-1", "4", "§ 4. Bortfall", "Den som avbryter programmet, har ikke rett til stønad."),
    *section("2002-02-02-2", "1", "§ 1. Ferie", "Arbeidstakeren har rett til ferie."),
    *section("2002-02-02-2", "2", "§ 2. Bolig", "Den som bor i kommunen, har rett til å stå på liste."),
]


def test_candidates_are_rights_in_a_law_that_speaks_of_the_kommune():
    found = rights(GRAPH)
    by_section = {r["section_number"] + "/" + r["law"][-1]: r for r in found["records"]}
    assert set(by_section) == {"2/1", "3/1", "4/1", "1/2", "2/2", "2/3"}
    assert by_section["2/1"]["candidate"] and by_section["2/1"]["names_a_kommune"] is False and by_section["2/1"]["kommune_duty_sections_in_law"] == 3
    assert by_section["3/1"]["candidate"] and by_section["3/1"]["forms"] == ["in_heading"] and by_section["3/1"]["statements"] == []
    assert by_section["4/1"]["candidate"] is False and by_section["4/1"]["forms"] == ["denies_a_right"]
    assert by_section["1/2"]["candidate"] is False                   # a right against an employer, in a law with no duty on a kommune
    assert by_section["2/3"]["candidate"] is False and by_section["2/3"]["kommune_duty_sections_in_law"] == 1  # one stray duty section in the law
    assert by_section["2/2"]["candidate"] and by_section["2/2"]["names_a_kommune"]
    assert by_section["2/1"]["id"] == "right:2001-01-01-1:2" and by_section["2/1"]["review_status"] == "unreviewed"
    report = found["report"]
    assert report["sections_with_the_words_of_a_right"] == 6 and report["candidate_sections"] == 3
    assert report["sections_marked_by_the_duty_reader"] == 4 and report["sections_marked_by_either_reader"] == 7
