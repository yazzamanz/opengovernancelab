"""Stored drafts a model wrote, let into the build only through the gate in ``ogl_publish.modeltext`` (issue #256).

The input is a file of drafts, one JSON object per line. No model is called: the drafts were written earlier. A draft
that passes is one row of ``model_text``. A draft that fails one check is left out whole, and the build's notes give
its id and the reasons, never its words. A draft that is not marked as rule 4 in AGENTS.md asks stops the build.
The lines of a kind in ``OTHER_KINDS`` are left to the step that has a gate for them.

The drafts can come in several files, which are read as one.

``guard`` runs last in every build, with or without drafts: a table that carries ``generated_by`` is text or a value a
model made, and only ``model_text`` may, so a later step cannot take model text past the gate. The exceptions are named
one by one in ``NOT_THROUGH_THE_GATE``, each with why, and the contract lists the same tables: the tables of the accuracy
count (issue #198), the decision sheets (issue #464), the kommuner's briefs and the ideas for services (issue #160) and the texts on coming changes (issue #568), which have gates of their own,
Regel-IDE's catalogue and its list of kommune services (issues #209, #866), the sources of each service on the list, the build bases and their list of solutions (issue #191), the list of services (issue #495),
the ties beside a section and those from SSB's counts to services (issue #191), the sections AI found a duty in (issues #327, #375), and what two models read out of
circulars (issue #152), the readings of DiBK's checklists and the doubts about them (issue #637), the demos (issue #638), the
possible faults in the rules (issue #697), what SIM Norge takes for granted, and which measure of the quality of life lies near a ministry (issue #1276). ``MARKS_HELD_BY`` names the hard check that holds the marks of each;
without that check, passed, the table is stopped too.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from ogl_ontology.checklists import DOUBT, READING
from ogl_ontology.groups.topics import load_figures, load_topics
from ogl_ontology.services import REASONING_ID

from .. import (  # one to a line, in alphabetical order (issue #620)
    countrybrief,
    decisionsheet,
    groups,
    kommunebrief,
    ministrybrief,
    ministryissue,
    ministrywork,
    perspectives,
    qualityoflife,
    rolebrief,
    serviceideas,
)
from ..api import (  # one to a line, in alphabetical order (issue #620)
    ASSIGNMENT_WAYS,
    ASSIGNMENT_WAY_ID,
    BACKGROUND_QUESTIONS,
    BACKGROUND_QUESTION_ID,
    BACKGROUND_WAYS,
    BACKGROUND_WAY_ID,
    CHANGE_ALTERNATIVES,
    CHANGE_ALTERNATIVE_ID,
    CITIZEN_WAYS,
    CITIZEN_WAY_ID,
    DEMAND_WAYS,
    DEMAND_WAY_ID,
    FIRM_WAYS,
    FIRM_WAY_ID,
    HAZARD_QUESTIONS,
    HAZARD_QUESTION_ID,
    HAZARD_WAYS,
    HAZARD_WAY_ID,
    MEETING_STEPS,
    MEETING_STEP_ID,
    NOTICE_QUESTIONS,
    NOTICE_QUESTION_ID,
    NOTICE_WAYS,
    NOTICE_WAY_ID,
    SECTION_WAY_ID,
    SECTION_WAY_SIDES,
    TOPIC_ASK_ID,
    TOPIC_DECIDES_ID,
    TOPIC_ID,
    TOPIC_SIDES,
    TOPIC_WAYS,
    TOPIC_WAY_ID,
    TOPIC_WAY_PARTS,
    section_way_key,
)
from ..build import Build
from ..english import LAW_KIND
from ..modeltext import OUTCOMES, REVIEW_STATUS, Sources, check_draft, is_day, mark, marking_faults, says_model_and_day
from ..tables import Column, Table
from . import accuracy, circularrequirements, dutyservices, moreduties
from .topics import SPENT

INPUT = "model_drafts"
# Kinds of line another step takes, each with the table it goes to.
OTHER_KINDS = {decisionsheet.KIND: decisionsheet.KIND, kommunebrief.KIND: kommunebrief.KIND, countrybrief.KIND: countrybrief.KIND, ministrybrief.KIND: ministrybrief.KIND, ministryissue.KIND: ministryissue.TABLE, ministrywork.KIND: ministrywork.TABLE, rolebrief.KIND: rolebrief.KIND, serviceideas.KIND: serviceideas.KIND, groups.KIND: groups.KIND, perspectives.TIE: perspectives.TIE, perspectives.BRIEF: perspectives.BRIEF, qualityoflife.TIE: qualityoflife.TIE,
               moreduties.KIND: "more_duty", dutyservices.KIND: "duty_service", "service_type": "service_type", "service_build_basis": "service_build_basis", "service_solution": "service_solution",
               "service_type_description": "service_type_description", "service_type_source": "service_type_source", "service_type_field": "service_type", "kommune_service": "service_type_kommune", "state_service": "service_type_state", "state_service_more": "state_service_more", "state_service_basis": "state_service_more", "appeal_rule": "service_type_appeal", "service_type_catalogue_service": "service_type_catalogue_service",
               "section_service_tie": "section_service_tie", "service_count_tie": "service_count",
               "budget_tie": "budget_tie", LAW_KIND: LAW_KIND, "eu_title_no": "eu_title_no", "lab_case": "lab_case", "lab_case_section": "lab_case_section", "simplification_sign": "simplification_sign", "simplification_rule_proposal": "simplification_rule_proposal", "scenario_law": "scenario_law",
               circularrequirements.KIND: "circular_requirement", "change_brief": "change_text", "change_pattern": "change_text", READING: READING, DOUBT: DOUBT, "service_prototype": "service_prototype", **{kind: kind for kind in ("life_event", "life_event_service", "simplification_proposal")}, "rule_fault": "rule_fault", "state_demand": "state_demand", "grant_change_tie": "state_grant_change_tie", "coming_demand": "coming_demand", "coming_alternative": "coming_alternative", "simulator_assumption": "simulator_assumption", "simulator_plan": "simulator_plan", "simulator_event": "simulator_event", "simulator_floor": "simulator_floor"}

MODEL_TEXT = Table(
    name="model_text", sources=(INPUT, "law_graph"),
    description="A text a language model wrote, that passed the citation and premise gate. Not reviewed by anyone.",
    key=("id",),
    columns=(
        Column("id", nullable=False), Column("kind", nullable=False, description="answer, proposal, summary, description or reasoning"),
        Column("question", description="the question the text answers, as it was put; set on every answer"),
        Column("written_on", nullable=False, description="the day the model wrote the text (YYYY-MM-DD)"),
        Column("generated_by", "json", nullable=False, description="model and version"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
        Column("outcome", nullable=False, description="answered, premise_corrected or declined (no claims, the model gave no answer)"),
        Column("premise_findings", "json", nullable=False, description="what the question takes for granted and the build contradicts: finding, mention, and "
                                                                        "text, a sentence this project's code wrote from the build; shown before the claims"),
        Column("claims", "json", nullable=False, description="the text: each claim with text and citations (section_id, document_id, number, quote, "
                                                              "in_force_state, in_force_note)"),
        Column("mark", nullable=False, description="the words that stand beside the text wherever it is shown: AI wrote it, model, date, not validated"),
    ))
TABLES = (MODEL_TEXT,)

def input_names(files: int) -> list[str]:
    """The names of the inputs when the drafts come in that many files."""
    return [INPUT if n == 1 else f"{INPUT}_{n}" for n in range(1, files + 1)]


# Tables that carry generated_by (AGENTS.md rule 4) and cannot go through the gate, each with the reason. A test holds the
# same list in the contract. Each keeps its own hard check that every row is unreviewed and says what made it.
NOT_THROUGH_THE_GATE: dict[str, str] = {
    **{t.name: "the accuracy count (issue #198): answers from fixed lists and no sentence, which its own step checks; it is a count an AI "
               "session made by reading, not text a model wrote" for t in accuracy.TABLES if any(c.name == "generated_by" for c in t.columns)},
    decisionsheet.KIND: "a decision sheet (issue #464): its shape is not a list of claims, so it has a gate of its own, ogl_publish.decisionsheet. "
                        "steps/decisionsheet.py holds every row unreviewed, with model, version and the AI mark.",
    "more_duty": "sections a model found a duty in (issues #327, #375): the section's own words and no sentence by the model. steps/moreduties.py holds every row "
                 "unreviewed, and a find by a model with both models, the day and the AI mark.",
    "duty_service": "what a duty asks for and which services meet it (issue #641): ids, the section's own words and a short name for what the user receives, no claim. "
                    "steps/dutyservices.py holds every row unreviewed, with both models, the day and the AI mark.",
    kommunebrief.KIND: "a kommune's brief (issue #160): it rests on figures of the build and on named sources, so it has a gate of its own, "
                       "ogl_publish.kommunebrief. steps/kommunebrief.py holds every row unreviewed, with model, version and the AI mark.",
    "change_text": "what a coming change means for a kommune (issue #568): it rests on the words of an act that is not in force yet, which the gate would refuse as "
                   "a source, so it has a gate of its own. steps/changetexts.py holds every row unreviewed, with model, version and the AI mark.",
    countrybrief.KIND: "the summary of the whole country for Stortinget: figures of the build and named sources, as a kommune's brief, and through the same gate "
                       "(ogl_publish.kommunebrief) with the figures of ogl_publish.countrybrief. steps/countrybrief.py holds every row unreviewed, with model, version and the AI mark.",
    ministrybrief.KIND: "the summary of a ministry (issue #634): figures of the build and named sources, as a kommune's brief, and through the same gate "
                        "(ogl_publish.kommunebrief) with the figures of ogl_publish.ministrybrief. steps/ministrybrief.py holds every row unreviewed, with model, version and the AI mark.",
    ministryissue.TABLE: "the issues a ministry should look at first: why each matters and ways to solve it, tied to audits, decisions, budget chapters and counts, and not to sections. ogl_publish.ministryissue "
                         "looks each of them up in the build. steps/ministryissue.py holds every row unreviewed, with model, version and the AI mark.",
    ministrywork.TABLE: "work in a ministry that automation and AI might ease: it rests on figures of how much work there is and on an assumption, not on sections. ogl_publish.ministrywork works the range out from "
                        "the two. steps/ministrywork.py holds every row unreviewed, with model, version and the AI mark.",
    rolebrief.KIND: "a brief for one role (issue #159): the same shape and the same gate as a kommune's brief, and every quote from the law is looked up in the build, by "
                    "ogl_publish.rolebrief. steps/rolebrief.py holds every row unreviewed, with model, version and the AI mark.",
    "service_type": "the list of services (issue #495): a name, who gets it and the sections it is read from, not a list of claims. steps/services.py holds "
                    "every row to a line of the drafts, word for word, unreviewed, with model, version and day.",
    serviceideas.KIND: "an idea for giving a service in another way (issue #160): it rests on what others have done as well as on law. ogl_publish.serviceideas holds it: what it says "
                       "of the law goes through check_claim, and steps/serviceideas.py holds every row unreviewed, with model, version and day.",
    groups.KIND: "which groups a law or a service is about: ids and the source's own words, no sentence a model wrote. steps/groups.py looks the words up and holds every row "
                 "unreviewed, with model, version and day.",
    perspectives.TIE: "which laws carry a theme of the Twin: ids and the law's own words, no sentence a model wrote. steps/perspectives.py looks the words up and holds every row "
                      "unreviewed, with model, version and day.",
    perspectives.BRIEF: "what a model makes of SSB's figures for one perspective of the Twin: it rests on figures and not on law, so it has a gate of its own, "
                        "ogl_publish.perspectives. steps/perspectives.py holds every row unreviewed, with model, version and day.",
    qualityoflife.TIE: "which measure of SSB's survey of the quality of life lies near a ministry's field (issue #1276): ids and a short reason with no figure in it, a proposal and no claim "
                       "about law. steps/qualityoflife.py checks every id and holds every row unreviewed, with model, version and day.",
    "service_type_source": "where each service on the list comes from (issue #866): ids, and what another's published list says of the service in its own words. steps/servicesources.py holds every "
                           "placing to a line of the drafts and every row unreviewed, with what made it and the day.",
    "service_type_state": "what only a service of the state has (issue #866): the body, its ministry, and a model's short notes on how far each section reaches, not a list of claims. "
                          "steps/stateservices.py looks up every quote in the law, and holds every row unreviewed, with model, version and day.",
    "service_type_kommune": "on which pages of the kommuner's own websites a model found a service (issue #866), and its short notes on how far each section reaches, not a list of claims. "
                            "steps/kommunepages.py looks up every quote in the law, and holds every row unreviewed, with model, version and day.",
    "state_service_more": "a service of a state body beside those above (issue #866): its name, who it is for and what the user gets, and a model's short notes on how far each section reaches, not a list of claims about the law. "
                          "steps/statemore.py looks up every quote in the law, and holds every row unreviewed, with model, version, day and the page it was found on.",
    "service_type_appeal": "where to complain, by when and who decides (issue #571): each short answer rests on the act's own words, which the gate cannot follow from one act to the services under it. "
                           "steps/appealrules.py looks up every quote in the law, shows no answer whose words are gone, and holds every row unreviewed, with model, version and day.",
    "service_type_description": "which sentences say what a service is (issue #527): the words are a law's or a public body's, looked up in the source, and a model "
                                "only picked them. steps/services.py holds every line unreviewed, with model, version and day.",
    "service_type_catalogue_service": "which service types a registered service is read as (issue #527): ids and no sentence. steps/services.py holds every line "
                                      "unreviewed, with model, version and day.",
    "section_service_tie": "a chapter or a document tied to a service (issue #191): ids and the law's own chapter titles, no sentence a model wrote. "
                           "steps/services.py holds every line and every row unreviewed, with model, version and day.",
    "service_count": "one of SSB's counts tied to a service (issue #191): ids and a few words for who is counted, beside SSB's own name for the figure, "
                     "and no claim about the law. steps/kostrafunctions.py holds every line and every row unreviewed, with model, version and day.",
    "regelide_kommune_service": "another's published list, made by AI, that names no model (issue #866): held by \"regelide kommune: every service is suggested, unreviewed and says what made it\".",
    "regelide_service": "another's published machine proposal that names no model (issue #209): held by \"regelide: every service is "
                        "suggested, unreviewed and says what made it\"",
    "circular_requirement": "what two models read out of circulars (issue #152): lines of a kind of their own, with the publishers' own words. steps/circularrequirements.py "
                            "holds every row to the document's own words, its place there, both models' names and being unreviewed.",
    "service_build_basis": "what is needed to build a service (issue #191): rules, steps and test cases, not a list of claims. ogl_ontology.services.build_basis "
                           "wants a source behind every rule, and the build looks each quote from the law up. steps/buildbasis.py holds every row unreviewed, with model and day.",
    "service_solution": "the build basis's list of systems that exist (issue #191): it says nothing about the law, so the gate, which asks for a section "
                        "behind every claim, cannot read it. steps/buildbasis.py holds every row unreviewed, with model and day.",
    LAW_KIND: "the laws in English (issue #1344): a translation of the law's own words and no claim about them, so there is nothing to cite but the section itself, which a mark of its words names. "
              "steps/lawsinenglish.py holds every row unreviewed, with model, version and the AI mark.",
    "eu_title_no": "a Norwegian working title for a new EU act (issue #1366): a translation of the EU's own English title and no claim about the law, so there is no section to cite. "
                   "steps/eutitles.py holds every row unreviewed, with model, version and the AI mark, and uses a line only while its English words are the act's own.",
    "budget_tie": "which posts of the state budget pay for what a law is about: the budget's own titles, looked up in the build, and a line on how the two belong together. The gate, which asks for a "
                  "section behind every claim, cannot read a pair for a whole law. steps/budgetties.py holds every row unreviewed, with model, version and day.",
    "lab_case": "one goal in Lovlab and what an AI model proposes to change in the rules to reach it: it rests on published reports as well as on law, and proposes law that is not there, which the gate cannot read. "
                "steps/labcases.py holds every claim to a section or a source, every number to what the claim rests on, and every row unreviewed, with model, version and day.",
    "lab_case_section": "what a section protects and what it means for a case in Lovlab, and for a few new words: a reading and a proposal, not a list of claims. steps/labcases.py looks the words it rests on up in "
                        "the section and holds every row unreviewed, with model, version and day.",
    "simplification_sign": "what can be done where a program finds a sign that a rule could be simpler (issue #1267), with what speaks for and against: it is about a kind of finding and says nothing of what one law says. "
                           "steps/simplification.py holds every row unreviewed, with model, version and day.",
    "simplification_rule_proposal": "a proposal to make rules simpler (issue #1267): it names acts that are repealed and rests on forms and copies as well as on law, which the gate refuses. steps/simplification.py holds it to the "
                               "findings it rests on, looks its quotes up in the law, counts its figures itself, and holds every row unreviewed, with model, version and day.",
    "scenario_law": "which section a choice in the simulator touches: it says what would have to change, which is no claim about the law as it stands. steps/scenariolaws.py looks the words it rests on "
                    "up in the section and holds every row unreviewed, with model, version and day.",
    READING: "which place in the law a checklist's words name (issue #637): ids and no sentence. steps/buildingchecklists.py holds every line unreviewed, with model, version and day.",
    DOUBT: "a checklist point whose cited place seems to be about something else (issue #637): it quotes the one section it is about, and two models were asked. "
           "steps/buildingchecklists.py looks the quote up word for word and holds every line unreviewed, with both models and the day.",
    "service_prototype": "a demo of a service (issue #638): how it was built and what was missing, and nothing about what the law says. steps/prototypes.py holds every row unreviewed, "
                         "with model, version and day.",
    "life_event": "something that happens in a life: words for it, what one needs and a question to work on. It says nothing about the law. steps/lifeevents.py holds every row unreviewed.",
    "life_event_service": "which service one meets in a life event and what it asks of the person. The sections it reaches are the service's own. steps/lifeevents.py holds every row unreviewed.",
    "simplification_proposal": "a proposal to make a life event simpler: a wish for how it could be, not what the law says. steps/lifeevents.py holds every row unreviewed.",
    "life_event_count": "SSB's figure for how many a life event happens to: the model only chose which figure, and what to call those who are counted. steps/lifeevents.py holds every row unreviewed.",
    "rule_fault": "a possible fault in a rule: what the source says, what it does not fit with, and a correction. It says that a rule is wrong and names acts that are repealed, which the "
                  "gate refuses, so it has rules of its own, ogl_publish.rulefaults. steps/rulefaults.py looks the words up in the build and holds every row unreviewed, with both models and the day.",
    "state_demand": "what an act changed in what a kommune must do (issue #1356), with the act's own words and the state's own words about the money. Many of the acts are not in force, and the money stands in a proposition, so the "
                    "gate, which wants a section in force behind every claim, cannot read it. steps/statedemands.py looks the words up in the build and holds every row unreviewed, with both models and the day.",
    "state_grant_change_tie": "what a row of the ministry's table of changes in the general grant is about (issue #1269): a section, an act or a law, or why none, from the row's own words. It holds no amount, and a tie "
                              "to an act or a law cites no section, which the gate wants. steps/statedemands.py looks the words up in the build and holds every row unreviewed, with model, version and the AI mark.",
    "coming_demand": "what is proposed, asked for or adopted and not in force (issue #1270), with the source's own words and how far it has come. It rests on papers and decisions and not on sections in force, so the gate cannot read "
                     "it. steps/comingdemands.py holds every row unreviewed, with the model and the day.",
    "coming_alternative": "what a kommune can answer or do about coming demands, with what speaks for and against it. It rests on rows of coming_demand, and says nothing about what the law says. steps/comingdemands.py holds every row "
                          "unreviewed, and checks that the demands are there.",
    "simulator_assumption": "what SIM Norge takes for granted where no source has a figure: numbers with what each is and why, and nothing about what the law says. steps/simulator.py holds every row "
                            "unreviewed, with model, version and the AI mark.",
    "simulator_plan": "a set of choices to try in SIM Norge, with what speaks for and against it in the words of the game. It says nothing about what the law says, and no figure in it is read: the model works "
                      "out what follows. steps/simulator.py holds every row unreviewed, with model, version and the AI mark.",
    "simulator_event": "something large that may happen, for SIM Norge: what is known, with a source behind each point, and the questions people must answer. The gate asks for a section behind every claim, and most of "
                       "these rest on reports. steps/simulator.py looks the words from each law up in the build, leaves a law out when they no longer stand there, and holds every row unreviewed with the AI mark.",
    "simulator_floor": "the game in two layers: needs, projects, numbers and proposed wordings. Most of it rests on figures and on judgement and not on law, so the gate cannot read it. steps/simulator.py looks the "
                       "words from each law up in the build, leaves a law out when they no longer stand there, and holds every row unreviewed with the AI mark.",
    "simulator_map": "the game on the map: the challenges the country cannot get around and what may happen, with a source and its words behind each fact and a guess behind each effect. Most of it rests on reports and "
                     "figures and not on law, so the gate cannot read it. steps/simulator.py holds every number to a source or to how it was reckoned, looks the words from each law up in the build, leaves a law out when "
                     "they no longer stand there, and holds every row unreviewed with the AI mark.",
}
# Where a table keeps the day of what generated_by names. The tables below have none: the accuracy count says its day in its notes, and Regel-IDE's lists name no model. A test holds that every other table has one.
DAY_COLUMNS = ("written_on", "drafted", "read_on")
NO_DAY_COLUMN = frozenset({*(t.name for t in accuracy.TABLES), "regelide_service", "regelide_kommune_service"})
MARKS_HELD_BY: dict[str, str] = {
    LAW_KIND: "laws in English: every row carries generated_by, review_status unreviewed and the AI mark",
    "eu_title_no": "EU titles in Norwegian: every row carries generated_by, review_status unreviewed and the AI mark",
    "budget_tie": "budget ties: every pair names the model that made it, is unreviewed and says why",
    "lab_case": "lab cases: every text names the model that made it, is unreviewed and says so",
    "lab_case_section": "lab cases: every text names the model that made it, is unreviewed and says so",
    "scenario_law": "scenario laws: every tie names the model that made it, is unreviewed and says why",
    **{t.name: accuracy.MARKING for t in accuracy.TABLES if any(c.name == "generated_by" for c in t.columns)},
    decisionsheet.KIND: "decision sheet: every row carries generated_by, review_status unreviewed and the AI mark",
    kommunebrief.KIND: "kommune brief: every row carries generated_by, review_status unreviewed and the AI mark",
    ministrybrief.KIND: "ministry brief: every row carries generated_by, review_status unreviewed and the AI mark",
    ministryissue.TABLE: "ministry issues: every row carries generated_by, review_status unreviewed and the AI mark",
    ministrywork.TABLE: "ministry work: every row carries generated_by, review_status unreviewed and the AI mark",
    countrybrief.KIND: "country brief: every row carries generated_by, review_status unreviewed and the AI mark",
    rolebrief.KIND: "role brief: every row carries generated_by, review_status unreviewed and the AI mark",
    serviceideas.KIND: "service ideas: every row carries generated_by, review_status unreviewed and the AI mark",
    groups.KIND: "group ties: every row carries generated_by, review_status unreviewed and the AI mark",
    perspectives.TIE: "perspective ties: every row carries generated_by, review_status unreviewed and the AI mark",
    perspectives.BRIEF: "perspective briefs: every row carries generated_by, review_status unreviewed and the AI mark",
    qualityoflife.TIE: "quality ties: every row carries generated_by, review_status unreviewed and the AI mark",
    "more_duty": moreduties.MARKING,
    "change_text": "change texts: every row carries generated_by, review_status unreviewed and the AI mark",
    "duty_service": dutyservices.MARKING,
    "circular_requirement": circularrequirements.MARKING,
    "regelide_kommune_service": "regelide kommune: every service is suggested, unreviewed and says what made it",
    "regelide_service": "regelide: every service is suggested, unreviewed and says what made it",
    "section_service_tie": "services: every tie from a section through its chapter or document is a draft, and says which model wrote it",
    "service_count": "service counts: every tie from a count to a service is a draft, and says which model wrote it",
    "service_build_basis": "build basis: every basis says which model wrote it and is unreviewed",
    "service_solution": "build basis: every solution is unreviewed and says which model wrote it and when",
    READING: "building checklists: every reading and every doubt is unreviewed and says which model wrote it and when",
    DOUBT: "building checklists: every reading and every doubt is unreviewed and says which model wrote it and when",
    "service_prototype": "service prototypes: every row is unreviewed and says which model wrote it and when",
    **{kind: f"life events: every row of {kind} is unreviewed and says which model wrote it and when" for kind in ("life_event", "life_event_service", "simplification_proposal")},
    "life_event_count": "life events: every row of life_event is unreviewed and says which model wrote it and when",  # it carries the marks of its event
    "rule_fault": "rule faults: every row is unreviewed and says which models wrote and checked it, and when",
    "simplification_sign": "simplification: every text by a model names the model, is unreviewed and says so",
    "simplification_rule_proposal": "simplification: every text by a model names the model, is unreviewed and says so",
    "service_type": "services: every service type is a line of the drafts given with --model-drafts, and says which model wrote it and when",
    "service_type_source": "services: every source of a service is unreviewed and says what made the entry, and which model placed it and when",
    "service_type_state": "state services: every row is unreviewed and says which model wrote it and when",
    "service_type_kommune": "kommune pages: every row is unreviewed and says which model wrote it and when",
    "service_type_appeal": "appeal rules: every row is unreviewed and says which model wrote it and when",
    "state_service_more": "more state services: every row is unreviewed and says which model wrote it and when",
    "service_type_description": "services: every choice of sentences is a line of the drafts for a service type, once, and says which model made it and when",
    "service_type_catalogue_service": "services: every reading of a registered service is a line of the drafts, once, and says which model made it and when",
    "state_demand": "state demands: every row says which models read it and when, and is unreviewed",
    "state_grant_change_tie": "state grant change ties: every tie says which model made it and when, and is unreviewed",
    "coming_demand": "coming demands: every row says which model read it and when, and is unreviewed",
    "coming_alternative": "coming demands: every row says which model read it and when, and is unreviewed",
    "simulator_assumption": "simulator: every assumption carries generated_by, review_status unreviewed and the AI mark",
    "simulator_plan": "simulator: every plan carries generated_by, review_status unreviewed and the AI mark",
    "simulator_event": "simulator: every event carries generated_by, review_status unreviewed and the AI mark",
    "simulator_map": "simulator: every part of the map carries generated_by, review_status unreviewed and the AI mark",
    "simulator_floor": "simulator: every part of the floor carries generated_by, review_status unreviewed and the AI mark",
}


def drafts_of(build: Build, own: str | None = None) -> list[Any]:
    """The lines of the files of drafts: those of the kind ``own``, or without it every line no other step takes. No line is in neither."""
    lines = moreduties.lines_of(build)
    kinds = [d.get("kind") if isinstance(d, dict) and isinstance(d.get("kind"), str) else None for d in lines]
    return [d for d, kind in zip(lines, kinds, strict=True) if (kind == own if own else kind not in OTHER_KINDS)]


def sources_of(build: Build, table: Table, own: str | None = None) -> tuple[str, ...]:
    """The table's sources, with the files its lines are in for the first file: the drafts can come in several."""
    kind = lambda line: line.get("kind") if isinstance(line, dict) and isinstance(line.get("kind"), str) else None  # noqa: E731
    files = moreduties.files_with(build, lambda line: kind(line) == own if own else kind(line) not in OTHER_KINDS)
    return (*(files or (INPUT,)), *(s for s in table.sources if s != INPUT))


def run(build: Build, options: Mapping[str, Any]) -> None:
    drafts = drafts_of(build)
    sources = Sources.of(build.rows("document"), build.rows("section"))
    rows, refused, badly_marked = [], [], []
    for number, draft in enumerate(drafts, start=1):
        if faults := marking_faults(draft) if isinstance(draft, dict) else ["draft"]:
            badly_marked.append((f"line {number}", faults))
            continue
        row, reasons = check_draft(draft, sources)
        if row is None:
            refused.append({"id": draft["id"], "reasons": reasons})
        else:
            rows.append(row)
    ids = Counter([r["id"] for r in rows] + [r["id"] for r in refused])
    twice = sorted(k for k, n in ids.items() if n > 1)
    build.add(replace(MODEL_TEXT, sources=sources_of(build, MODEL_TEXT)), [r for r in rows if r["id"] not in twice])

    build.check_none("model text: every draft names its model and version, its day and review_status unreviewed", badly_marked)
    build.check_none("model text: no draft is there twice", twice)
    # The workbenches find these by their id (api.change_alternatives_of, api.background_texts_of, api.notice_texts_of, api.hazard_texts_of, api.ministry_texts_of, api.area_texts_of): one with another name would be shown nowhere, and nobody would know.
    two_sided = [f"{start}{kind}" for start, kinds in ((CHANGE_ALTERNATIVE_ID, CHANGE_ALTERNATIVES), (BACKGROUND_WAY_ID, BACKGROUND_WAYS), (NOTICE_WAY_ID, NOTICE_WAYS), (HAZARD_WAY_ID, HAZARD_WAYS), (ASSIGNMENT_WAY_ID, ASSIGNMENT_WAYS), (DEMAND_WAY_ID, DEMAND_WAYS), (FIRM_WAY_ID, FIRM_WAYS), (CITIZEN_WAY_ID, CITIZEN_WAYS)) for kind in kinds]
    named = {f"{name}-{side}" for name in two_sided for side in ("for", "against")} | {start + kind for start, kinds in ((BACKGROUND_QUESTION_ID, BACKGROUND_QUESTIONS), (NOTICE_QUESTION_ID, NOTICE_QUESTIONS), (HAZARD_QUESTION_ID, HAZARD_QUESTIONS)) for kind in kinds}
    build.check_none("model text: every draft on an alternative is for or against one the workbench has, and is marked as a proposal",
                     [d["id"] for d in drafts if isinstance(d, dict) and str(d.get("id")).startswith((CHANGE_ALTERNATIVE_ID, "background-", "notice-", "hazard-", "assignment-", "demand-", "firm-", "citizen-")) and (d["id"] not in named or d.get("kind") != "proposal")])
    # An alternative written for one section (api.section_ways_of): what it could be there, for and against. One for a section this build lacks is told of in the notes.
    way = re.compile(rf"{SECTION_WAY_ID}({'|'.join(CHANGE_ALTERNATIVES)})-({'|'.join(SECTION_WAY_SIDES)})-(\d{{4}}-\d{{2}}-\d{{2}}-\d+-p-[a-z0-9-]+)")
    ours = [(d, way.fullmatch(str(d.get("id")))) for d in drafts if isinstance(d, dict) and str(d.get("id")).startswith(SECTION_WAY_ID)]
    build.check_none("model text: every draft of an alternative for one section says what, for or against, and which section, is a proposal, and names the text it was written from",
                     [d["id"] for d, m in ours if not m or d.get("kind") != "proposal" or not all(isinstance(x, dict) and x.get("text_version") for c in d.get("claims") or [] if isinstance(c, dict) for x in c.get("citations") or [])])
    marks: dict[str, set[str]] = {}
    for r in rows:
        if m := way.fullmatch(r["id"]):
            marks.setdefault(m[1] + "-" + m[3], set()).add(r["mark"])
    build.check_none("model text: the three parts of an alternative for one section have the same model and day", sorted(k for k, v in marks.items() if len(v) > 1))
    keys = {section_way_key(s["document_id"], s["number"]) for s in build.rows("section") if s["number"]}
    build.check_none("model text: both sides of an alternative have the same model and day, since one mark stands for the two",
                     sorted(name for name in two_sided if len({r["mark"] for r in rows if r["id"] in (f"{name}-for", f"{name}-against")}) > 1))
    build.check_none("model text: a question to the minister or an agency is one question", [r["id"] for r in rows if r["id"].startswith((BACKGROUND_QUESTION_ID, NOTICE_QUESTION_ID, HAZARD_QUESTION_ID)) and (len(r["claims"]) != 1 or not r["claims"][0]["text"].endswith("?"))])
    # The page before the meeting finds these by their id too (api.meeting_steps_of), and shows the law's sentence beside each step.
    build.check_none("model text: every draft on a meeting is for before, during or after it, is an answer, and quotes the law in every claim",
                     [d["id"] for d in drafts if isinstance(d, dict) and str(d.get("id")).startswith(MEETING_STEP_ID)
                      and (d["id"] not in {MEETING_STEP_ID + when for when in MEETING_STEPS} or d.get("kind") != "answer"
                           or not all(c.get("citations") and all(x.get("quote") for x in c["citations"]) for c in d.get("claims") or [] if isinstance(c, dict)))])
    # The pages for a topic (api.topics_of) find theirs in the same way.
    topics = [t.id for t in load_topics()]
    ways = [f"{TOPIC_WAY_ID}{topic}-{kind}" for topic in topics for kind in TOPIC_WAYS]
    of_topics = {f"{TOPIC_ASK_ID}{figure}-{side}" for figure in [f.id for f in load_figures()] + [SPENT + t for t in topics] for side in TOPIC_SIDES} | {f"{way}-{part}" for way in ways for part in TOPIC_WAY_PARTS} | {TOPIC_DECIDES_ID + t for t in topics}
    build.check_none("model text: every draft on a topic is for a topic or a figure the pages have, and is marked as a proposal",
                     [d["id"] for d in drafts if isinstance(d, dict) and str(d.get("id")).startswith(TOPIC_ID) and (d["id"] not in of_topics or d.get("kind") != "proposal")])
    build.check_none("model text: the three parts of a way to go on a topic have the same model and day, since one mark stands for them",
                     [way for way in ways if len({r["mark"] for r in rows if r["id"].startswith(way + "-")}) > 1])
    build.check_none("model text: a question beside a figure is one question, and then what can lie behind the figure",
                     [r["id"] for r in rows if r["id"].startswith(TOPIC_ASK_ID) and (len(r["claims"]) != 2 or not r["claims"][0]["text"].endswith("?") or r["claims"][1]["text"].endswith("?"))])
    # What was written is read again, apart from the code that let it in.
    build.check_none("model text: every row carries generated_by, review_status unreviewed and the AI mark",
                     [r["id"] for r in rows if not (r["generated_by"].get("model") and r["generated_by"].get("version") and r["review_status"] == REVIEW_STATUS
                                                    and r["mark"] == mark(r["kind"], r["generated_by"], r["written_on"]))])
    build.check_none("model text: every claim cites a section of this build that is not repealed, in a document not marked as not in force",
                     [r["id"] for r in rows for c in r["claims"] if not c["citations"] or any(
                         x["section_id"] not in sources.sections or sources.sections[x["section_id"]]["status"] == "repealed"
                         or sources.state(sources.sections[x["section_id"]]["document_id"], r["written_on"]) in (None, "not_in_force") for x in c["citations"])])
    build.check_none("model text: no question with a false premise is simply answered",
                     [r["id"] for r in rows if r["outcome"] not in OUTCOMES or (r["premise_findings"] and r["outcome"] == "answered")])
    build.notes["model_text"] = {
        "drafts": len(drafts), "shown": len(rows), "refused": sorted(refused, key=lambda r: r["id"]),
        "refused_by_reason": dict(sorted(Counter(reason for r in refused for reason in r["reasons"]).items())),
        "alternatives_for_a_section_not_here": sorted({m[3] for _, m in ours if m} - keys),
        "shown_with_a_corrected_premise": sum(1 for r in rows if r["premise_findings"]), "reviewed": 0,
        "what_the_gate_does_not_see": "whether a claim follows from the section it cites, whether it names the right one of the section's ledd, a letter or number under a ledd, a ledd inside a numbered part (\"nr. 4 sjette ledd\"), and a false premise about what a section says",
    }


def _marks_without_model_or_day(build: Build) -> list[str]:
    """Every line of the drafts and every row of a table that does not keep the model's version and the day apart, each in its own field (issue #976)."""
    found = [f"line {n}: {line.get('id') if isinstance(line, Mapping) else None}" for n, line in enumerate(moreduties.lines_of(build), 1)
             if not (isinstance(line, Mapping) and says_model_and_day(line.get("generated_by"), line.get("written_on")))]
    for name, table in build.tables.items():
        columns = {c.name for c in table.columns}
        if "generated_by" not in columns:
            continue
        day = next((c for c in DAY_COLUMNS if c in columns), None)
        for r in build.rows(name):
            made = r["generated_by"]
            if made and (isinstance(made, Mapping) and is_day(made.get("version")) if day is None else not says_model_and_day(made, r[day])):
                found.append(f"{name}: {', '.join(str(r[k]) for k in table.key)}")
    return found


def guard(build: Build, options: Mapping[str, Any]) -> None:
    build.check_none("model text: every line and every row made by a model has the model's version, and the day in a field of its own", _marks_without_model_or_day(build))
    passed = {c["check"] for c in build.checks if c["passed"]}
    build.check_none("model text: no table but model_text and those NOT_THROUGH_THE_GATE names carries generated_by, so none goes past the gate",
                     sorted(name for name, table in build.tables.items()
                            if name != MODEL_TEXT.name and any(c.name == "generated_by" for c in table.columns)
                            and (name not in NOT_THROUGH_THE_GATE or MARKS_HELD_BY[name] not in passed)))
    # A service type whose description a model wrote names the draft (issue #450). A draft the gate refused is told of in the notes.
    if "service_type_description" in build.tables and MODEL_TEXT.name in build.tables:
        known = {r["id"] for r in build.rows(MODEL_TEXT.name)} | {r["id"] for r in build.notes["model_text"]["refused"]}
        build.check_none("model text: the draft a service type's description names is among the drafts",
                         [r["model_text_id"] for r in build.rows("service_type_description") if r["model_text_id"] and r["model_text_id"] not in known])
        # Issue #455: why each service rests on its sections. One the gate refused is shown nowhere and told of in the notes; one nobody wrote stops the build.
        named = {r["reasoning_text_id"] for r in build.rows("service_type") if r["reasoning_text_id"]}
        build.check_none("model text: every service type has its reasoning among the drafts, and no reasoning is for another",
                         sorted(named - known) + sorted(k for k in known - named if k.startswith(REASONING_ID)))
