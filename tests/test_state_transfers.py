"""The state budget's posts 60 to 69, classified by side and by the words of their own names (issue #14, first part)."""

from ogl_ontology.budget.transfers import level_as_named, transfers


def test_level_is_read_from_the_words_of_the_names_only():
    assert level_as_named("Rammetilskudd til kommuner", "Innbyggertilskudd") == "kommune"
    assert level_as_named("Rammetilskudd til fylkeskommuner", "Innbyggertilskudd") == "fylkeskommune"
    assert level_as_named("Kompensasjon for merverdiavgift", "Tilskudd til kommuner og fylkeskommuner") == "kommune og fylkeskommune"
    assert level_as_named("Statens vegvesen", "Utbedring på fylkesveier for tømmertransport") == "fylkeskommune"
    assert level_as_named("Kommunale helse- og omsorgstjenester", "Tilskudd til vertskommuner") == "kommune"
    assert level_as_named("Barnehager", "Toppet bemanning i barnehagene") == "not_named"          # everyone knows; the names do not say
    assert level_as_named("IT- og ekompolitikk", "Elektronisk kommunikasjon") == "not_named"       # "kommunikasjon" is not a kommune


def line(kapittel, post, name, kapittel_name, adopted, year=2026, group="transfers_to_kommuner"):
    return {"id": f"budget:state:{year}:{kapittel}:{post}", "year": year, "kapittel": kapittel, "kapittel_name": kapittel_name, "post": post,
            "post_name": name, "post_group": group, "side": "income" if int(kapittel) >= 3000 else "expenditure",
            "fagdepartement": {"id": "05", "name": "Et departement"}, "adopted": adopted, "appropriation": adopted}


LINES = [
    line("0571", "60", "Innbyggertilskudd", "Rammetilskudd til kommuner", 700), line("0572", "60", "Innbyggertilskudd", "Rammetilskudd til fylkeskommuner", 200),
    line("0231", "60", "Toppet bemanning i barnehagene", "Barnehager", 60), line("0671", "60", "Integreringstilskudd", "Bosetting av flyktninger", 40),
    line("3855", "60", "Kommunale egenandeler", "Statlig forvaltning av barnevernet", -30),
    line("0571", "21", "Spesielle driftsutgifter", "Rammetilskudd til kommuner", 5, group="operations"),
    line("0571", "60", "Innbyggertilskudd", "Rammetilskudd til kommuner", 650, year=2025),
]
LINKS = [
    {"id": "budget-link:ramme-k", "kind": "general_grant", "target": "", "level": "kommune", "kapittel": "0571", "posts": [], "post_group": "transfers_to_kommuner"},
    {"id": "budget-link:ramme-f", "kind": "general_grant", "target": "", "level": "fylkeskommune", "kapittel": "0572", "posts": [], "post_group": "transfers_to_kommuner"},
    {"id": "budget-link:bhg", "kind": "earmarked_grant", "target": "service_area:barnehage", "level": "kommune", "kapittel": "0231", "posts": ["60"], "post_group": ""},
    {"id": "budget-link:bhg-stat", "kind": "state_operations", "target": "service_area:barnehage", "level": "stat", "kapittel": "0231", "posts": [], "post_group": "operations"},
]


def test_every_post_60_to_69_of_the_year_is_classified_by_its_side():
    record = transfers(LINES, 2026, LINKS)
    assert [(p["kapittel"], p["post"], p["class"]) for p in record["posts"]] == [
        ("0231", "60", "transfer_out"), ("0571", "60", "transfer_out"), ("0572", "60", "transfer_out"), ("0671", "60", "transfer_out"), ("3855", "60", "payment_in")]
    summary = record["summary"]
    assert summary["posts"] == 5 and summary["by_class"] == {"transfer_out": 4, "payment_in": 1}
    assert summary["adopted_transfers_out"] == 1000 and summary["adopted_payments_in"] == -30


def test_curated_links_are_joined_and_nothing_is_guessed_for_the_rest():
    record = transfers(LINES, 2026, LINKS)
    by_post = {p["kapittel"]: p for p in record["posts"]}
    assert [link["kind"] for link in by_post["0571"]["curated_links"]] == ["general_grant"]
    assert by_post["0231"]["curated_links"][0]["target"] == "service_area:barnehage" and len(by_post["0231"]["curated_links"]) == 1
    assert by_post["0671"]["curated_links"] == [] and by_post["0671"]["level_as_named"] == "not_named"
    summary = record["summary"]
    assert summary["transfers_out_with_a_curated_link"] == {"posts": 3, "adopted": 960, "share_of_adopted": 0.96}
    assert summary["transfers_out_without_a_curated_link"]["posts"] == 1
    assert summary["by_kind_of_curated_link"]["general_grant"] == {"posts": 2, "adopted": 900, "share_of_adopted": 0.9}
    assert summary["transfers_out_by_level_as_named"]["not_named"] == {"posts": 2, "adopted": 100, "share_of_adopted": 0.1}
    assert summary["largest_without_a_curated_link"][0]["budget_line"] == "budget:state:2026:0671:60"


def test_the_packaged_links_are_read_when_none_are_given():
    record = transfers(LINES, 2026)
    assert {p["kapittel"]: bool(p["curated_links"]) for p in record["posts"]}["0571"] is True
