"""Every answer the API gives is shown somewhere on the portal, or the list below says why it is not (issue #429).

A source that is read, built and answered, but that no page asks for, is work no reader can see. Kommunalt rapporteringsregister
and the sections that ask for reporting stood like that. The check reads the page's source for the last fixed part of each
route; it does not judge whether the page shows enough of what the answer holds.
"""

from __future__ import annotations

import importlib
import pkgutil
import re
from pathlib import Path

from ogl_publish import steps
from ogl_publish.api import ROUTES
from ogl_publish.build import Table

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
NOT_SHOWN = {
    "/v1/state-demands": "shown on the front page, under Kommune: the build writes it into tvilling/krav.json (issue #1356)",
    "/v1/life-events": "waits for Borgerreisen on the new front page, the next pull request of the life events",
    "/v1/documents/{id}/eu-act-mentions": "each single mention, for machines; the document's page shows them per act from /v1/documents/{id}/eu-acts",
    "/v1/lookup": "for machines that have an address or a citation; the page's search answers a reader",
    "/v1/simplification": "shown on the new surfaces under /tvilling/ (Lovverk, Forenkle), which read tvilling/forenkling.json made from the same rows; this test reads only site/portal",
    "/v1/simulator-map": "waits for the pages of SIM Norge on the map, the last parts of issue #1181",
    "/v1/forms-not-in-packs": "a part of /v1/form-links, for machines; the pages count from /v1/form-links, so that a basis nobody could look up is counted too (issue #1030)",
}

# Columns of the build that no page names, each with the reason. A new column gets a place on a page, or a line here.
_ID = "an id or a file name that ties rows together, for machines"
_VERSION = "which version of this project's reader made the row; the build is stopped when it is not the version that was measured"
_ANOTHER = "the page shows the same fact from another column or from the answer that joins it"
NOT_NAMED = {
    ("kommune_ahead", "topic_id"): "the change stands on the page of its topic",
    ("kommune_grant", "topic_id"): "the scheme stands on the page of its topic",
    **{(table, name): "shown on the front page, under Kommune, from tvilling/krav.json (issues #1356 and #1270)" for table, names in {
        "state_demand": ("act_year", "act_url", "words_stand", "falls_on", "force_from", "label_nb", "money_says", "money_quote", "money_source", "money_url", "objection_nb",),
        "state_grant_change": ("source_title",),
        "coming_demand": ("falls_on", "stage_nb", "force_from", "label_nb", "today_nb", "source_title"),
        "coming_alternative": ("for_nb", "against_nb"),
    }.items() for name in names},
    **{("state_grant_change_tie", name): "in data/state_demands.json, for whoever checks a tie; the page shows the law, the section and why (issue #1269)" for name in ("demand_ids", "named_nb", "words_stand")},
    **{(f"simplification_{table}", name): "shown on the new surfaces under /tvilling/ (Lovverk, Forenkle); this test reads only site/portal"
       for table, name in (("finding", "section_ids"), ("finding", "guards"), ("finding", "lane"), ("sign", "lane"), ("rule_proposal", "lane"))},
    ("simplification_finding", "method_version"): "which version of the program found it, for machines",
    **{(table, name): "waits for Borgerreisen on the new front page, the next pull request of the life events" for table, name in (
        ("life_event", "priority_list"), ("life_event", "short_label"), ("life_event", "typical_age"), ("life_event_link", "by_section"), ("life_event_service", "instead_of_group"))},
    **{(table, "life_event_id"): _ID for table in ("life_event_count", "life_event_link", "life_event_service", "simplification_proposal")}, ("life_event_count", "count_id"): _ID,
    ("eu_title_no", "english"): "the EU's own English words, which the page shows already as the official title; the build only checks the translation against them (issue #1366)",
    ("service_cost", "provider"): "/tvilling/ has it as `who` in lag-folk.json and sets apart the services a kommune does not give (issue #1320)",
    ("service_cost", "users_that_year"): "the cost for one is the sum divided by these, and the page shows the cost for one with its year",
    **dict.fromkeys((("work_hours", "hours_a_week"), ("work_hours", "million_hours")), "waits for a view of the freed hours in SIM Norge (issue #933)"),
    ("topic_figure", "topic_id"): _ID, ("topic_figure_kommune", "topic_id"): _ID, ("topic_figure_kommune", "figure_id"): _ID, ("topic_figure_size", "figure_id"): _ID,
    **{("topic_figure", name): "SSB's code for the figure: it is in the link to the figure at SSB, which the page has beside it" for name in ("contents_code",)},
    ("topic_figure", "own_arithmetic"): "divided_by says the same and how, and the page shows that",
    ("kor_link", "duty_id"): _ID, ("checklist_reading", "point_id"): _ID, ("checklist_doubt", "point_id"): _ID, ("checklist_doubt", "should_be_section_id"): _ANOTHER,
    ("kostra_function_count", "count_id"): _ID,
    **{(table, name): "/v1/law-stack gives each law as a short list, in the order it says, and the stack on Lovendringer (law_stack.js) reads it by place"
       for table, names in (("law_sheet", ("law_id", "from_date", "to_date", "repealed_by", "to_is_sure", "has_text")), ("law_sheet_section", ("law_id", "to_date"))) for name in names},
    **{(table, name): "a part of the grant the page gives whole; the change is the same" for table, name in (("state_grant_year", "proposed_innbyggertilskudd"), ("state_grant_year", "innbyggertilskudd"),
                                                                                                             ("state_grant_kommune", "proposed_innbyggertilskudd"), ("state_grant_kommune", "innbyggertilskudd"))},
    ("rule_power", "method_version"): _VERSION,
    ("state_service_more", "none_kind"): "the same reason in one word, for counting; the page shows the reason in the model's own words (why_none)",
    ("service_type_description", "model_text_id"): _ID,
    ("service_type_appeal", "document_ids"): "the answer gives them with their titles as `documents`, which the page shows",
    **{("service_build_basis", name): _ANOTHER for name in ("section_ids", "regulation_ids")},
    ("service_solution", "licence_basis"): "how the licence was read; the page shows the licence, and the link goes to the code where it stands",
    ("local_regulation", "source_file"): _ID, ("local_regulation_basis", "regulation_id"): _ID, ("regelide_kommune_form", "service_id"): _ID, ("regelide_kommune_service_basis", "service_id"): _ID,
    ("local_regulation", "issuer_level"): "used to tie a regulation to a kommune; the page shows who made it, or the kommune", ("local_regulation", "kommune_county"): "used to tell two kommuner of one name apart",
    ("local_regulation", "bases_on_a_section"): "a count of the links the page lists",
    ("regelide_kommune_service_basis", "not_mapped"): "the page says which legal bases are not in the data; the reason is for the one who mends it",
    ("regelide_service_basis", "service_id"): _ID, ("regelide_service", "legal_bases_in_build"): "a count of the sections the page lists",
    ("regelide_service_basis", "not_mapped"): "the page says of each address that it does not point to exactly one section; which of the four reasons is for the one who mends it",
    ("service_type_catalogue_service", "catalogue_service_id"): _ID,
    ("catalogue_service", "authority_organisation_number"): _ID, ("section", "source_anchor"): _ID,
    ("document", "source_path"): _ID, ("act_origin", "source_file"): _ID,
    ("service_area_link", "age_rule_section_id"): _ID, ("reference", "from_id"): _ID, ("reference", "from_kind"): _ID,
    ("reference", "target_law"): _ID, ("reference", "target_section"): _ID,
    ("duty_candidate", "kinds_version"): _VERSION, ("duty_candidate", "method_version"): _VERSION,
    ("reporting_duty", "method_version"): _VERSION, ("supervision_power", "method_version"): _VERSION,
    ("form", "legal_bases_in_the_packs"): _ANOTHER, ("kor_duty", "legal_bases_in_the_packs"): _ANOTHER,
    ("service_type", "legal_bases_in_build"): _ANOTHER, ("storting_case", "first_event"): _ANOTHER,
    ("document_change", "from_date"): _ANOTHER, ("act_origin", "laws_changed"): _ANOTHER,
    ("section_change_marking", "source_file"): _ID, ("section_change_marking", "in_note"): _ANOTHER,
    ("section_change_marking", "paths"): "the act's own path to each marked part, for machines; the page names the section",
    ("section", "lovdata_url_built_by"): "says who put the address together, for machines",
    ("eu_act_mention", "act_well_formed"): "a mark on how Lovdata wrote the number, for the build's checks",
    ("eu_act_mention", "starred"): "a mark on how Lovdata wrote the number, for the build's checks",
    ("document", "valid_to"): "empty for every document in the packs: they hold what is current",
    ("kor_link", "on_the_duty_list"): "a comparison with the project's own list of candidates; the section's page shows both",
    ("supervision_power", "duty_kind"): "a guess from the words; the page shows over whom, which it is made from",
    ("catalogue_service", "authority_form"): "used to count the bodies that are a kommune; the page shows the body's name",
    ("document_indicator", "sections_with_a_note"): "a count for machines; the document's own list of changes shows the notes",
    ("document", "valid_from"): "sent to the page under a shorter name, for the lab",
    ("storting_vote", "alternative_to"): "Stortinget gives an id only; the page says that alternatives stand as two rows",
    ("section_kostra_indicator", "contents_code"): _ID, ("section_kostra_indicator_kommune", "indicator_id"): _ID,
    ("section_kostra_indicator", "dimensions"): "the exact cell asked for in SSB's table, for machines; the page names the figure and the table",
    ("section_kostra_indicator", "sum_over_kommuner"): "for the build's checks; the page shows each kommune's figure",
    ("model_text", "premise_findings"): "for answers to questions; the build has none, only descriptions and decision sheets",
    **{(f"accuracy_{name}", "counted_by"): _ANOTHER for name in ("section", "reference", "link")},
    ("accuracy_figure", "value_case"): _ANOTHER,
    ("accuracy_reference", "by_range"): "how the text wrote the reference; the page names the section it lands on",
    ("accuracy_link", "stated_document"): _ANOTHER, ("accuracy_link", "stated_numbers"): _ANOTHER,
    ("service_type_source", "source_id"): _ID, ("outside_text", "source_anchor"): _ID, ("more_duty", "method_version"): _VERSION,
    ("outside_text", "lovdata_url_built_by"): "says who put the address together, for machines",
    ("storting_hearing", "state_as_written"): "Stortinget's own word for the state; the page says what the deadline shows",
    ("ministry_consultation", "status_as_written"): "the site's own word for the state, kept by hand there; the deadline says more",
    ("circular_requirement", "circular_kind"): _ANOTHER,
    ("circular_requirement", "settled_by"): "the model that settled seven of the rows; the page names the two that read every row",
    ("outdated_reference", "set_aside"): "the page's answer leaves out the rows set aside and says so; the reason for each stands in the data (issue #559)",
    ("outdated_reference", "method_version"): _VERSION, ("outdated_reference_check", "reference_id"): _ID,
    ("outdated_reference_fault", "reference_id"): _ID, ("outdated_reference_fault", "fault_id"): _ID,
    ("link_status", "carried_by"): "where the address stands, for the one who mends it; the note stands at the link itself",
    ("link_status", "final_url"): "for the one who mends the address; the page says that the link led to a front page",
    ("ministry_budget", "post_group"): "the page has the sums, one for each kind of expense",
    ("state_budget_post", "post_group"): "the same kind of expense, for Lovlab and the simulators that read the shared file",
    **{("simulator_people", name): "SIM Norge's model gets it by year and age in one list; the page shows the people it gives" for name in ("lives_on", "without_moves")},
    ("ministry_budget", "ministry_from"): "how a new chapter got its ministry; the caveat on the page says it in words",
    ("ministry_staff", "employees"): _ANOTHER, ("ministry_staff", "data_url"): _ID, ("ministry_line", "data_url"): _ID,
    ("ministry_line", "position"): "the order the page shows the lines in",
    ("ministry_work", "position"): "the page keeps the order of the answer, and says that it is no ranking",
    ("ministry_issue", "position"): "the page puts the issues in order by the same rule, so that a reader can turn a sign off",
    ("perspective_figure", "position"): "the order the page shows the figures in", ("perspective_figure", "data_url"): _ID,
    ("quality_of_life", "data_url"): _ID,
    ("ministry_line", "bands"): "the age groups behind the arithmetic, for one who wants to do it again; the page says how it is done",
    ("ministry_audit", "ministries_from"): "which part of the text named the ministry; the caveat on the page says it in words",
    ("ministry_audit", "grades_of"): "the page shows the part that is about its own ministry, as own_grades",
    ("link_status", "names_the_form"): "a sign for a person to look at, and not a dead link; the page claims nothing from it",
    ("form_link_cause", "link_id"): "the key that ties a cause to its row of form_link; the answer carries the cause on the row as not_found (issue #1273)",
    ("form_link", "regulation_with_the_same_number"): "the page names that regulation from not_found, whose act_id and act_title are the same (issue #1273)",
}


def asked_for(route: str, source: str) -> bool:
    last = [part for part in route.removeprefix("/v1").split("/") if part and not part.startswith("{")][-1]
    listed = {name for names in re.findall(r"\[([^\[\]]*)\]\.map\(\w+ => api\(", source) for name in re.findall(r'"([\w-]+)"', names)}   # ["a", "b"].map(of => api(… + of))
    return last in listed or re.search(r"/" + re.escape(last) + r"(?![\w-])", source) is not None


def test_every_route_is_asked_for_by_a_page_or_has_a_reason():
    source = "\n".join(part.read_text("utf-8") for part in sorted(SRC.glob("*.js")))
    unseen = {route.path for route in ROUTES if not asked_for(route.path, source)}
    assert unseen == set(NOT_SHOWN), "a new answer needs a place on the portal, or a reason in NOT_SHOWN; one that is shown needs no reason"


def test_the_check_sees_a_route_no_page_asks_for():
    assert asked_for("/v1/sections/{id}/kor-duties", 'api("/kor-duties")') and not asked_for("/v1/kor", 'api("/kor-duties")')
    assert asked_for("/v1/sections/{id}/court-decisions", '["court-decisions", "comments"].map(of => api("/sections/" + id + "/" + of))')
    assert not asked_for("/v1/sections/{id}/court-decisions", 'link("court-decisions", "Se alle")')


def test_every_column_of_the_build_is_named_by_a_page_or_has_a_reason():
    """The name standing in the page's source is a weak sign that it is shown, but a column named nowhere cannot be."""
    source = "\n".join(part.read_text("utf-8") for part in (*sorted(SRC.glob("*.js")), SRC.parent / "reader.js"))
    modules = [importlib.import_module(f"{steps.__name__}.{found.name}") for found in pkgutil.iter_modules(steps.__path__)]
    tables = {value.name: value for module in modules for value in vars(module).values() if isinstance(value, Table)}
    unnamed = {(name, column.name) for name, table in tables.items() for column in table.columns
               if not re.search(rf"\b{re.escape(column.name)}\b", source)}
    assert unnamed == set(NOT_NAMED), "a new column needs a place on the portal, or a reason in NOT_NAMED; one that is named needs no reason"


def test_the_pages_of_forms_and_duties_rank_no_body_by_burden():
    """The hours are estimates. The tables open by name and a reader sorts them; no tile gives a place or names who asks for most."""
    lists = (SRC / "lists.js").read_text("utf-8")
    analysis = lists[lists.index("function formsAnalysis"):lists.index("// One table for both addresses")]
    assert "sort: 0 }" in analysis and ".sort(" not in analysis
    assert "Plass etter" not in lists and "Flest fra" not in lists
