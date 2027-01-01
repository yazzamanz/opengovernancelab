"""Command line: build, load, publish, serve. See the package docstring."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ogl_ontology.checklists import POINTS_FILE

from . import factwords
from .build import NOT_PROTECTED, OPEN_DOCUMENTS, PUBLIC_STATEMENTS, SHORT_QUOTES, Build, BuildFailed, Input, publish
from .store import load

KOR = "Kilde: Brønnøysundregistrene, Kommunalt rapporteringsregister"
BRREG = "Kilde: Brønnøysundregistrene, Oppgaveregisteret."
LOVTIDEND = "Kilde: Lovdata, Norsk Lovtidend avd. I (Lovdatas åpne data)."
LOVTIDEND_II = "Kilde: Lovdata, Norsk Lovtidend avd. II (Lovdatas åpne data)."
STORTINGET = "Kilde: Stortinget, data.stortinget.no (NLOD)."
SSB = "Kilde: Statistisk sentralbyrå, KOSTRA (tabell 12367, 12368, 12364, 12143, 14522, 11980, 12275, 12003, 11758, 11970, 11975, 12160, 12269, 12292, 12596, 12597, 12870, 13995, 14523, 05973, 11974, 11995, 11996, 12183, 12216, 12559, 12905), befolkning og hvor mange livshendelser gjelder (tabell 05540, 05703, 06683, 06726, 06913, 07459, 08145, 09659, 09660, 10914, 11628, 11742, 13086, 13586, 13702, 14821)."
REGJERINGEN = "Kilde: regjeringen.no"
SSB_STATE = "Kilde: Statistisk sentralbyrå (statens ansatte, brukere av statlige tjenester, folkemengde og framskriving, og tallene SIM Norge starter fra)."
SSB_INDICATORS = "Kilde: Statistisk sentralbyrå, KOSTRA (tabell 13124)."
FDK = "Kilde: Digitaliseringsdirektoratet, Felles datakatalog (data.norge.no)."
DRAFTS = "Utkast skrevet av en språkmodell, fra Lovdatas data, tallene i bygget og navngitte offentlige kilder."
# Ours is the drafting. The words of public bodies that some drafts quote are not ours to license, and no publisher states a licence for them.
DRAFTS_LICENCE = "Apache-2.0 (not stated for the words of public bodies quoted in it)"
LINK_CHECK = "Prosjektets egen kontroll av lenkene på portalen."
LOVDATA = "Inneholder data under Norsk lisens for offentlige data (NLOD 2.0) tilgjengeliggjort av Stiftelsen Lovdata."


def _bodies() -> Input:
    """Which ministry Enhetsregisteret has above a body: a committed list read from the register (``scripts/public_bodies.py``)."""
    from .steps import publishedguidance, stateservices

    return Input(name=stateservices.BODIES, path=str(stateservices.BODIES_FILE), source="brreg-enhetsregisteret", licence=None, licence_verified=False, reuse_basis=OPEN_DOCUMENTS,
                 attribution=stateservices.BODIES_ATTRIBUTION, retrieved_at=max(r["read_on"] for r in publishedguidance.rows_of(stateservices.BODIES_FILE)))


def _build(args: argparse.Namespace) -> int:
    # The steps read the sources and need the parser; loading and serving a build do not, so they are imported here.
    from .steps import (  # one to a line, in alphabetical order (issue #620)
        appealrules,
        budgetties,
        buildbasis,
        changedsections,
        changes,
        changetexts,
        comingchanges,
        comingdemands,
        countrybrief,
        decisionsheet,
        duties,
        dutyservices,
        euacts,
        euchanges,
        eutitles,
        formcauses,
        formpreviews,
        formrepeals,
        forms,
        groups,
        hearings,
        inforcedecrees,
        kommuneahead,
        kommunebrief,
        kommunegrants,
        kommunemeetings,
        kommuneoutlook,
        kommunesources,
        kor,
        kostrafunctions,
        kostraindicators,
        kostraparts,
        labcases,
        lawcases,
        lawgraph,
        lawsinenglish,
        lawstack,
        lifeevents,
        linkstatus,
        localregulations,
        markings,
        ministries,
        ministrybrief,
        ministryissue,
        ministrywork,
        modeltext,
        moreduties,
        origin,
        outdatedreferences,
        pastyear,
        pendingbills,
        perspectives,
        publishedguidance,
        qualityoflife,
        referenceseries,
        regelide,
        regelidekommune,
        reporting,
        robek,
        rolebrief,
        rulepower,
        rundskrivcomments,
        scenariolaws,
        screening,
        servicecosts,
        serviceideas,
        serviceproduction,
        services,
        serviceuse,
        simplification,
        simulator,
        statedemands,
        stategrants,
        statemore,
        stateservices,
        supervision,
        topics,
    )

    steps = [lawgraph.run, euacts.run, changes.run]
    if args.forms or args.form_links:
        if not (args.forms and args.form_links):
            print("--forms and --form-links go together", file=sys.stderr)
            return 2
        steps.append(forms.run)
    inputs = [Input(name=lawgraph.INPUT, path=str(args.corpus_graph), source="lovdata", licence="NLOD-2.0", licence_verified=True,
                    attribution=LOVDATA, retrieved_at=args.retrieved_at)]
    for name, path in (("laws_pack", args.laws), ("regulations_pack", args.forskrifter)):
        inputs.append(Input(name=name, path=str(path), source="lovdata", licence="NLOD-2.0", licence_verified=True,
                            attribution=LOVDATA, retrieved_at=args.retrieved_at))
    if args.forms and args.form_links:
        # Brønnøysundregistrene publishes its open data under NLOD; the terms for this API are not confirmed by the publisher.
        for name, path in (("forms", args.forms), ("form_links", args.form_links)):
            inputs.append(Input(name=name, path=str(path), source="brreg-oppgaveregisteret", licence="NLOD-2.0 (not confirmed by the publisher)",
                                licence_verified=False, reuse_basis=OPEN_DOCUMENTS, attribution=BRREG, content_sha256=forms.records_sha256(path), sha256_covers=forms.COVERS))
        inputs.append(_bodies())   # the ministry above each form's owner (issue #1562)
    if args.law_origin:
        # Lovdata's open packs of Norsk Lovtidend. Lovdata's list of the files names no licence for them, so the licence is not
        # marked as verified. The owner decided on 20 December 2026 that the source is used and named.
        inputs.append(Input(name=origin.INPUT, path=str(args.law_origin), source="lovdata-lovtidend", licence="NLOD-2.0 (not stated for these files by the publisher)",
                            licence_verified=False, reuse_basis=NOT_PROTECTED, attribution=LOVTIDEND, content_sha256=origin.records_sha256(args.law_origin), sha256_covers=origin.COVERS))
        steps.append(origin.run)
    if args.law_changes:
        # The same open packs of Norsk Lovtidend: the sections each amending act marks as ones it changes (issue #206). The connector's
        # manifest beside the file says whether its run passed its checks and from which year every act marks its changes.
        inputs.append(Input(name=markings.INPUT, path=str(args.law_changes), source="lovdata-lovtidend", licence="NLOD-2.0 (not stated for these files by the publisher)",
                            licence_verified=False, reuse_basis=NOT_PROTECTED, attribution=LOVTIDEND, content_sha256=markings.records_sha256(args.law_changes), sha256_covers=markings.COVERS))
        steps.append(markings.run)
    if args.in_force_decrees:
        # The same open packs of Norsk Lovtidend: the regulations that set a law in force (issue #283).
        inputs.append(Input(name=inforcedecrees.INPUT, path=str(args.in_force_decrees), source="lovdata-lovtidend", licence="NLOD-2.0 (not stated for these files by the publisher)",
                            licence_verified=False, reuse_basis=NOT_PROTECTED, attribution=LOVTIDEND, content_sha256=inforcedecrees.records_sha256(args.in_force_decrees), sha256_covers=inforcedecrees.COVERS))
        steps.append(inforcedecrees.run)
    if args.repeals:
        # The same open packs of Norsk Lovtidend: the laws and regulations each act says it repeals whole (issue #554). The step reads the two packs of current law too.
        inputs.append(Input(name=outdatedreferences.INPUT, path=str(args.repeals), source="lovdata-lovtidend", licence="NLOD-2.0 (not stated for these files by the publisher)",
                            licence_verified=False, reuse_basis=NOT_PROTECTED, attribution=LOVTIDEND, content_sha256=outdatedreferences.records_sha256(args.repeals), sha256_covers=outdatedreferences.COVERS))
        if args.reference_checks:
            # Rows somebody has checked against a source (issue #559): written by hand in this repository, from readers' reports whose source was opened.
            inputs.append(Input(name=outdatedreferences.CHECKS, path=str(args.reference_checks), source="this project's checks of possible outdated references", licence="Apache-2.0", licence_verified=False,
                                attribution="Kontrollene av mulige utdaterte henvisninger er skrevet i prosjektet, fra leseres meldinger med lenke til kilden."))
        steps.append(outdatedreferences.run)
        if args.forms:
            steps.append(formrepeals.run)  # which act repeals a basis a form states (issue #1014)
        announcements = args.repeals.with_name(changedsections.FILE)
        if announcements.exists():
            # The day each act was announced, and what it says takes effect "straks": the connector writes it beside repeals.jsonl, from the same files (issue #1089).
            inputs.append(Input(name=changedsections.ANNOUNCEMENTS, path=str(announcements), source="lovdata-lovtidend", licence="NLOD-2.0 (not stated for these files by the publisher)",
                                licence_verified=False, reuse_basis=NOT_PROTECTED, attribution=LOVTIDEND, content_sha256=changedsections.records_sha256(announcements), sha256_covers=changedsections.COVERS))
    lengths = args.law_changes.with_name(lawstack.FILE) if args.law_changes and args.repeals and args.in_force_decrees else None
    if lengths and lengths.exists():
        # How long the sections of each law were and are made: the connector writes it beside law_changes.jsonl, from the same files (issue #963).
        inputs.append(Input(name=lawstack.INPUT, path=str(lengths), source="lovdata-lovtidend", licence="NLOD-2.0 (not stated for these files by the publisher)",
                            licence_verified=False, reuse_basis=NOT_PROTECTED, attribution=LOVTIDEND, content_sha256=lawstack.records_sha256(lengths), sha256_covers=lawstack.COVERS))
    if args.ministry_consultations and not args.storting_hearings:
        print("--ministry-consultations needs --storting-hearings: one step reads both", file=sys.stderr)
        return 2
    if args.law_cases and not args.law_origin:
        print("--law-cases needs --law-origin: a case is set next to the act Lovtidend names for its law decision", file=sys.stderr)
        return 2
    if args.law_cases:
        # Stortinget's data service: the law cases of the sessions that were read, with their events and vote counts.
        inputs.append(Input(name=lawcases.INPUT, path=str(args.law_cases), source="stortinget", licence="NLOD", licence_verified=True,
                            attribution=STORTINGET, retrieved_at=lawcases.read_on(args.law_cases), content_sha256=lawcases.records_sha256(args.law_cases), sha256_covers=lawcases.COVERS))
        steps.append(lawcases.run)  # after origin: it sets each case next to the act Lovtidend names for its law decision
    if args.service_area_links or args.kommune_costs:
        if not (args.service_area_links and args.kommune_costs):
            print("--service-area-links and --kommune-costs go together", file=sys.stderr)
            return 2
        # The links are this project's own and unreviewed. The figures are SSB's (KOSTRA accounts and users). SSB states CC BY 4.0;
        # the contract does not mark it as verified. The owner decided on 20 December 2026 that the source is used and named.
        inputs.append(Input(name=servicecosts.LINKS, path=str(args.service_area_links), source="ogl_ontology.groups, on lovdata", licence="NLOD-2.0", licence_verified=True,
                            attribution=LOVDATA, content_sha256=servicecosts.records_sha256(args.service_area_links), sha256_covers=servicecosts.COVERS))
        inputs.append(Input(name=servicecosts.COSTS, path=str(args.kommune_costs), source="ssb-kostra", licence="CC-BY-4.0 (as SSB states it; not marked verified in the contract)",
                            licence_verified=False, attribution=SSB, retrieved_at=servicecosts.read_on(args.kommune_costs), content_sha256=servicecosts.records_sha256(args.kommune_costs), sha256_covers=servicecosts.COVERS))
        steps.append(servicecosts.run)
        steps.append(serviceproduction.run)
        # Where each kommune publishes its own meetings (issue #605): addresses only, kept in the repository. No publisher states a licence for them.
        inputs.append(Input(name=kommunesources.INPUT, path=str(kommunesources.FILE), source=kommunesources.SOURCE, licence=None, licence_verified=False, reuse_basis=OPEN_DOCUMENTS,
                            attribution=kommunesources.ATTRIBUTION))
        steps.append(kommunesources.run)  # after service costs: it keeps the kommuner that have figures of their own
        steps.append(topics.run)  # after service costs: it takes residents and spending from its tables
        # The state's register of kommuner with an economy out of balance (ROBEK), kept in the repository with the day of the edition and where it was read.
        inputs.append(Input(name=robek.INPUT, path=str(robek.FILE), source=robek.SOURCE, licence=None, licence_verified=False, reuse_basis=OPEN_DOCUMENTS, attribution=robek.ATTRIBUTION))
        steps.append(robek.run)
        # What each kommune gets from the state next year, from the ministry's circular after the vote, kept in the repository in the same way.
        inputs.append(Input(name=stategrants.INPUT, path=str(stategrants.FILE), source=stategrants.SOURCE, licence=None, licence_verified=False, reuse_basis=OPEN_DOCUMENTS, attribution=stategrants.ATTRIBUTION))
        steps.append(stategrants.run)
    if args.kommune_outlook:
        if not args.kommune_costs:
            print("--kommune-outlook needs --kommune-costs: the figures stand on the page of a kommune that has figures of its own", file=sys.stderr)
            return 2
        # What a kommune should see coming (issue #636), one file per source. The licence flag is the connector's: true only when the publisher states it for these data.
        # The kommuner's coming meetings (issue #822) are read by the same connector and come in the same way, in a shape of their own, and so do the schemes they can apply to for money and the changes on their way.
        figures = 0
        for path in args.kommune_outlook:
            found = kommuneoutlook.document(path)
            terms = found["licence"]
            own = {step.TYPE: step for step in (kommunemeetings, kommunegrants, kommuneahead)}.get(found["type"])
            if own:
                inputs.append(Input(name=own.INPUT, path=str(path), source=own.SOURCE, licence=None, licence_verified=False, reuse_basis=OPEN_DOCUMENTS,
                                    attribution=terms["attribution"], retrieved_at=found["retrieved_at"][:10],
                                    content_sha256=kommuneoutlook.records_sha256(path), sha256_covers=kommuneoutlook.COVERS))
                steps.append(own.run)
                continue
            figures += 1
            inputs.append(Input(name=kommuneoutlook.INPUT + found["source"], path=str(path), source=kommuneoutlook.SOURCES[found["source"]], licence=terms["claimed"], licence_verified=terms["verified"],
                                reuse_basis=None if terms["claimed"] else OPEN_DOCUMENTS, attribution=terms["attribution"], retrieved_at=found["retrieved_at"][:10],
                                content_sha256=kommuneoutlook.records_sha256(path), sha256_covers=kommuneoutlook.COVERS))
        if figures:
            steps.append(kommuneoutlook.run)
    if args.regelide_kommune:
        # Regel-IDE's list of kommune services with the kommuner's forms (issue #866). The list states NLOD 2.0; the step checks it again.
        # Before the services: their list takes the entries in (steps/servicesources.py).
        inputs.append(Input(name=regelidekommune.INPUT, path=str(args.regelide_kommune), source=regelidekommune.SOURCE, licence="NLOD-2.0", licence_verified=True,
                            attribution=regelidekommune.ATTRIBUTION, content_sha256=regelidekommune.records_sha256(args.regelide_kommune), sha256_covers=regelidekommune.COVERS))
        steps.append(regelidekommune.run)
    if args.service_guides and not args.service_types:
        print("--service-guides needs --service-types: the pages say what a service type is", file=sys.stderr)
        return 2
    if args.service_types or args.catalogue_services:
        if not (args.service_types and args.catalogue_services):
            print("--service-types and --catalogue-services go together", file=sys.stderr)
            return 2
        if not args.model_drafts:
            print("--service-types needs --model-drafts: models wrote the service types, and the build takes them only as drafts", file=sys.stderr)
            return 2
        # The service types are this project's own draft, on Lovdata's text. The catalogue is Felles datakatalog: its dataset page states
        # CC0; the contract does not mark it verified. The owner decided on 20 December 2026 that the source is used and named.
        inputs.append(Input(name=services.TYPES, path=str(args.service_types), source="ogl_ontology.services, on lovdata", licence="NLOD-2.0", licence_verified=True,
                            attribution=LOVDATA))
        if not any(i.name == stateservices.BODIES for i in inputs):
            inputs.append(_bodies())
        inputs.append(Input(name=services.CATALOGUE, path=str(args.catalogue_services), source="fdk", licence="CC0-1.0 (as the dataset's page states it; not marked verified in the contract)",
                            licence_verified=False, attribution=FDK, content_sha256=services.records_sha256(args.catalogue_services), sha256_covers=services.COVERS))
        if args.service_guides:
            # Helsedirektoratet's guide pages that say what a service is (issue #454). As for its comments below: no licence is stated for these pages.
            inputs.append(Input(name=services.GUIDES, path=str(args.service_guides), source="helsedirektoratet",
                                licence="NLOD (as Helsedirektoratet states it for its open data; not marked verified for these pages)",
                                licence_verified=False, reuse_basis=PUBLIC_STATEMENTS, attribution="Kilde: Helsedirektoratet",
                                content_sha256=services.records_sha256(args.service_guides), sha256_covers=services.COVERS))
        steps.append(services.run)  # after forms and service areas: it points at both
        steps.append(statemore.run)  # after services: a line may name one of them
    if args.kostra_functions:
        # SSB's sums for the whole country per KOSTRA function (issue #191). SSB states CC BY 4.0; the contract does not mark it verified.
        inputs.append(Input(name=kostrafunctions.INPUT, path=str(args.kostra_functions), source="ssb-kostra", licence="CC-BY-4.0 (as SSB states it; not marked verified in the contract)",
                            licence_verified=False, attribution=SSB, retrieved_at=kostrafunctions.read_on(args.kostra_functions), content_sha256=kostrafunctions.records_sha256(args.kostra_functions), sha256_covers=kostrafunctions.COVERS))
        steps.append(kostrafunctions.run)  # after services: it names the service types of each function
        # What each function contains, in the words of the ministry's guide to the accounts, kept in the repository with its edition and address.
        inputs.append(Input(name=kostraparts.GUIDE, path=str(kostraparts.GUIDE_FILE), source="kdd-kostra-veileder", licence=None, licence_verified=False, reuse_basis=OPEN_DOCUMENTS, attribution=kostraparts.GUIDE_ATTRIBUTION))
        steps.append(kostraparts.run)  # after the functions: it takes each of them apart
    if args.storting_budget and not args.state_budget:
        print("--storting-budget needs --state-budget: DFØ says which ministry a chapter belongs to", file=sys.stderr)
        return 2
    # What a ministry's page shows (issue #634). DFØ states no licence for the file; the owner's rule is that a public body's figures are open.
    for name, path, source, licence, verified, basis, attribution in (
            (ministries.BUDGET, args.state_budget, "dfo", None, False, OPEN_DOCUMENTS, "Kilde: Direktoratet for forvaltning og økonomistyring (DFØ), statsregnskapet.no."),
            (ministries.DECISIONS, args.storting_budget, "stortinget", "NLOD", True, None, STORTINGET),
            (ministries.SSB, args.state_services, "ssb", "CC-BY-4.0 (as SSB states it; not marked verified in the contract)", False, None, SSB_STATE),
            (ministries.AUDITS, args.storting_audits, "stortinget", "NLOD", True, None, STORTINGET + " Riksrevisjonens konklusjoner, slik kontroll- og konstitusjonskomiteens innstillinger gjengir dem.")):
        if path:
            inputs.append(Input(name=name, path=str(path), source=source, licence=licence, licence_verified=verified, reuse_basis=basis, attribution=attribution,
                                retrieved_at=kostrafunctions.read_on(path), content_sha256=kostrafunctions.records_sha256(path), sha256_covers=kostrafunctions.COVERS))
    if args.storting_audits:   # a public body's own report, published by Stortinget: open content
        inputs.append(Input(name=ministries.REPORTS, path=str(ministries.REPORTS_FILE), source="stortinget-reports", licence=None, licence_verified=False, reuse_basis=OPEN_DOCUMENTS,
                            attribution="Kilde: Riksrevisjonen, rapportene slik Stortinget har publisert dem.", retrieved_at=max(r["read_on"] for r in publishedguidance.rows_of(ministries.REPORTS_FILE))))
    if args.storting_audits and args.state_budget and args.state_services and args.model_drafts:   # what a ministry's issues rest on beside its figures (scripts/ministry_priorities.py)
        for name, path, source, licence, attribution in (
                (ministryissue.REQUESTS, ministryissue.REQUESTS_FILE, "stortinget", "NLOD", STORTINGET),
                (ministryissue.PROPOSALS, ministryissue.PROPOSALS_FILE, "regjeringen-kudos", None, "Kilde: departementenes budsjettforslag (Prop. 1 S), lest i Kudos hos DFØ.")):
            inputs.append(Input(name=name, path=str(path), source=source, licence=licence, licence_verified=bool(licence), reuse_basis=None if licence else OPEN_DOCUMENTS,
                                attribution=attribution, retrieved_at=max(r["read_on"] for r in publishedguidance.rows_of(path))))
        inputs.append(Input(name=ministryissue.FACTS, path=str(ministryissue.FACTS_FILE), source=ministryissue.FACTS_SOURCE, licence=None, licence_verified=False, reuse_basis=SHORT_QUOTES,
                            attribution="Korte sitater og tall fra kilden som står ved hvert av dem.", retrieved_at=max(r.get("read_on", "") for r in publishedguidance.rows_of(ministryissue.FACTS_FILE))))
    if args.state_budget or args.state_services or args.storting_audits:
        steps.append(ministries.run)
    if args.state_services and not args.model_drafts:
        steps.append(perspectives.run)
    if args.regelide:
        # Regel-IDE's open service catalogue (issue #209), read by the connector at a pinned commit. The catalogue states NLOD 2.0 in its
        # own data, so the licence is verified; the step checks the statement again. The owner said yes to the source on 21 December 2026.
        inputs.append(Input(name=regelide.INPUT, path=str(args.regelide), source=regelide.SOURCE, licence="NLOD-2.0",
                            licence_verified=True, attribution=regelide.ATTRIBUTION, content_sha256=regelide.records_sha256(args.regelide), sha256_covers=regelide.COVERS))
        steps.append(regelide.run)
    if args.form_definitions:
        # The definitions of forms in Altinn, as the public bodies that own the forms publish them. No licence is stated; the texts are their own (contract, section 6).
        inputs.append(Input(name=formpreviews.INPUT, path=str(args.form_definitions), source=formpreviews.SOURCE, licence=None, licence_verified=False, reuse_basis=OPEN_DOCUMENTS, attribution=formpreviews.ATTRIBUTION,
                            retrieved_at=formpreviews.read_on(args.form_definitions), content_sha256=formpreviews.records_sha256(args.form_definitions), sha256_covers=formpreviews.COVERS))
        steps.append(formpreviews.run)
    if args.kostra_indicators:
        # Figures of SSB's beside the section each bears on (issue #233). SSB states CC BY 4.0; the contract does not mark it verified. The ties
        # are this project's own draft and travel with the code.
        inputs.append(Input(name=kostraindicators.TIES, path=str(kostraindicators.TIES_FILE), source="this project's ties from KOSTRA cells to sections, unreviewed",
                            licence="Apache-2.0", licence_verified=False, attribution="Koblingene er prosjektets utkast og er ikke validert."))
        inputs.append(Input(name=kostraindicators.FIGURES, path=str(args.kostra_indicators), source="ssb-kostra", licence="CC-BY-4.0 (as SSB states it; not marked verified in the contract)",
                            licence_verified=False, attribution=SSB_INDICATORS, retrieved_at=kostraindicators.read_on(args.kostra_indicators), content_sha256=kostraindicators.records_sha256(args.kostra_indicators), sha256_covers=kostraindicators.COVERS))
        steps.append(kostraindicators.run)
    if args.duties:
        # This project's own reading of the laws in the graph: the words are Lovdata's, the marking is ours and is not reviewed.
        inputs.append(Input(name=duties.INPUT, path=str(args.duties), source="lovdata, read by ogl_ontology.duties", licence="NLOD-2.0",
                            licence_verified=True, attribution=LOVDATA))
        steps.append(duties.run)
        steps.append(reporting.run)  # reads the marked sentences of the duty candidates
        steps.append(supervision.run)  # reads the law graph itself, and is set beside the duty candidates
    if args.kor_duties or args.kor_links:
        if not (args.kor_duties and args.kor_links and args.duties):
            print("--kor-duties and --kor-links go together, and with --duties: each basis is set beside the duty candidates", file=sys.stderr)
            return 2
        # The licence flag is the connector's: true only when it read Brønnøysundregistrene's own statement of NLOD 2.0 for this register in the same run.
        licence, verified = kor.licence_of(args.kor_duties)
        for name, path in ((kor.DUTIES, args.kor_duties), (kor.LINKS, args.kor_links)):
            inputs.append(Input(name=name, path=str(path), source="brreg-kor", licence=licence, licence_verified=verified, reuse_basis=None if verified else OPEN_DOCUMENTS,
                                attribution=KOR, content_sha256=kor.records_sha256(path), sha256_covers=kor.COVERS))
        steps.append(kor.run)
    if args.rundskriv_comments:
        # Helsedirektoratet's comments to the sections of the laws it publishes "med kommentarer". The directorate states NLOD for
        # the content of its open data APIs; these are ordinary web pages, so the licence is not marked as verified (rule 6). The
        # owner gave the source his yes on 21 December 2026 (issue #191).
        inputs.append(Input(name=rundskrivcomments.INPUT, path=str(args.rundskriv_comments), source="helsedirektoratet",
                            licence="NLOD (as Helsedirektoratet states it for its open data; not marked verified for these pages)",
                            licence_verified=False, reuse_basis=PUBLIC_STATEMENTS, attribution="Kilde: Helsedirektoratet",
                            retrieved_at=rundskrivcomments.fetched_on(args.rundskriv_comments),  # a build can use an earlier copy (issue #432)
                            content_sha256=rundskrivcomments.records_sha256(args.rundskriv_comments), sha256_covers=rundskrivcomments.COVERS))
        # The ministries' circulars that are issued under one section, kept in the repository since regjeringen.no does not answer the build.
        inputs.append(Input(name=rundskrivcomments.MINISTRY, path=str(rundskrivcomments.MINISTRY_FILE), source="ministry-circulars", licence=None, licence_verified=False, reuse_basis=PUBLIC_STATEMENTS,
                            attribution=rundskrivcomments.ministries(), retrieved_at=rundskrivcomments.fetched_on(rundskrivcomments.MINISTRY_FILE),
                            content_sha256=rundskrivcomments.records_sha256(rundskrivcomments.MINISTRY_FILE), sha256_covers=rundskrivcomments.COVERS))
        # Which circulars and guides the state has published, by title and address (issue #497), kept in the repository for the same reason.
        for name, (path, source, attribution) in publishedguidance.INPUTS.items():
            inputs.append(Input(name=name, path=str(path), source=source, licence=None, licence_verified=False, reuse_basis=PUBLIC_STATEMENTS, attribution=attribution,
                                retrieved_at=max(r["read_on"] for r in publishedguidance.rows_of(path))))
        steps.append(publishedguidance.run)
    for publisher, path in ((rundskrivcomments.UDIR, args.udir_guidance), (rundskrivcomments.NAV, args.nav_guides),
                            (rundskrivcomments.NAV_STATEMENTS, args.nav_statements), (rundskrivcomments.BUFDIR, args.bufdir_documents),
                            (rundskrivcomments.BUFDIR_STATEMENTS, args.bufdir_statements)):
        if path:
            # Rundskriv and veiledere that name sections (issue #152). The owner gave these sources his yes on 21 December 2026 (issue #191).
            inputs.append(Input(name=publisher.input, path=str(path), source=publisher.source, licence=publisher.licence, licence_verified=publisher.licence_verified, reuse_basis=publisher.reuse_basis,
                                attribution=publisher.attribution, retrieved_at=rundskrivcomments.fetched_on(path),
                                content_sha256=rundskrivcomments.records_sha256(path), sha256_covers=rundskrivcomments.COVERS))
    if args.court_decisions or args.recommendations:
        from .steps import legalsources

        if args.recommendations and not args.law_origin:
            print("--recommendations needs --law-origin: Lovtidend says which act a recommendation led to", file=sys.stderr)
            return 2
        # The court's own summaries (issue #153): no licence is stated; official texts of a court, åndsverkloven § 14. Stortinget states NLOD (issue #151).
        for name, path, source, licence, verified, credit in (
                (legalsources.RULINGS, args.court_decisions, "domstol", None, False, "Kilde: Høyesterett, domstol.no."),
                (legalsources.RECOMMENDATIONS, args.recommendations, "stortinget", "NLOD", True, STORTINGET)):
            if path:
                inputs.append(Input(name=name, path=str(path), source=source, licence=licence, licence_verified=verified, reuse_basis=legalsources.REUSE_BASIS[name], attribution=credit,
                                    retrieved_at=legalsources.fetched_on(path), content_sha256=legalsources.records_sha256(path), sha256_covers=legalsources.COVERS))
        steps.append(legalsources.run)  # after changes and origin: which act changed a section, and which recommendation it came from
    if args.bill_remarks:
        from .steps import billremarks, legalsources

        if not args.law_origin:
            print("--bill-remarks needs --law-origin: Lovtidend says which act a bill led to", file=sys.stderr)
            return 2
        # The ministries' remarks in the government's bills, read at Kudos (issue #574). The service states no licence.
        inputs.append(Input(name=billremarks.BILLS, path=str(args.bill_remarks), source="kudos", licence=None, licence_verified=False, reuse_basis=billremarks.REUSE_BASIS,
                            attribution="Kilde: regjeringens lovproposisjoner, lest i Kudos (DFØ).", retrieved_at=legalsources.fetched_on(args.bill_remarks),
                            content_sha256=legalsources.records_sha256(args.bill_remarks), sha256_covers=billremarks.COVERS))
        steps.append(billremarks.run)
    if args.eu_new_acts:
        from .steps import legalsources

        # "Cellar data and metadata is dedicated to the public domain in accordance with the Creative Commons CC0 1.0 Universal Public Domain Dedication deed": https://op.europa.eu/en/web/cellar/legal-notice
        inputs.append(Input(name=euchanges.INPUT, path=str(args.eu_new_acts), source="eurlex", licence="CC0-1.0", licence_verified=True,
                            attribution="Kilde: Den europeiske unions publikasjonskontor (Cellar, dataene bak EUR-Lex).", retrieved_at=legalsources.fetched_on(args.eu_new_acts),
                            content_sha256=legalsources.records_sha256(args.eu_new_acts), sha256_covers=euchanges.COVERS))
        steps.append(euchanges.run)  # after the EU acts the packs link, and after the duties
    if args.rundskriv_comments or args.udir_guidance or args.nav_guides or args.nav_statements or args.bufdir_documents or args.bufdir_statements:
        steps.append(rundskrivcomments.run)  # one table for all of them
    if args.storting_hearings:
        inputs.append(Input(name=hearings.HEARINGS, path=str(args.storting_hearings), source="stortinget", licence="NLOD", licence_verified=True, attribution=STORTINGET,
                            retrieved_at=hearings.read_on(args.storting_hearings), content_sha256=hearings.records_sha256(args.storting_hearings), sha256_covers=hearings.COVERS))
        # An empty file is a night the feed did not answer: the build then has no such table, and the page says so.
        if args.ministry_consultations and args.ministry_consultations.stat().st_size:
            # regjeringen.no states no licence for text, so none is marked as verified (rule 6). The owner said yes to this feed on 22 December 2026.
            inputs.append(Input(name=hearings.CONSULTATIONS, path=str(args.ministry_consultations), source="regjeringen.no", licence=None, licence_verified=False,
                                reuse_basis=PUBLIC_STATEMENTS, attribution=REGJERINGEN, content_sha256=hearings.records_sha256(args.ministry_consultations), sha256_covers=hearings.COVERS))
        steps.append(hearings.run)  # after services and duties: it reads the words against both
    if args.law_cases:
        steps.append(pendingbills.run)  # after the cases, and after services and duties as hearings: it reads the titles with the same reader
    if args.link_status:
        # What each outside link answered when scripts/link_status.py last asked (issue #424). It is this project's own work
        # and comes under its own licence; the step takes no words from the pages. No publisher states that, so it is not marked as verified (rule 6).
        inputs.append(Input(name=linkstatus.INPUT, path=str(args.link_status), source="this project's link check", licence="Apache-2.0", licence_verified=False,
                            attribution=LINK_CHECK, retrieved_at=linkstatus.checked_on(args.link_status)))
        steps.append(linkstatus.run)
    if args.local_regulations:
        # Lovdata's open packs of Norsk Lovtidend avd. II, the local regulations (issue #276). As for avd. I, Lovdata's list of the
        # files names no licence for them, so the licence is not marked as verified. The owner said yes to them on 26 December 2026.
        inputs.append(Input(name=localregulations.INPUT, path=str(args.local_regulations), source="lovdata-lovtidend",
                            licence="NLOD-2.0 (not stated for these files by the publisher)", licence_verified=False, reuse_basis=NOT_PROTECTED, attribution=LOVTIDEND_II,
                            content_sha256=localregulations.records_sha256(args.local_regulations), sha256_covers=localregulations.COVERS))
        steps.append(localregulations.run)
    if args.fact_words and not args.model_drafts:
        print("--fact-words needs --model-drafts: the words are for the facts of the summaries among them", file=sys.stderr)
        return 2
    if args.model_drafts:
        # Texts a language model wrote earlier, each let in only through the gate (issue #256). They are marked as AI and
        # unreviewed; no model is called here. No publisher states a licence for the file, so it is not marked as verified (rule 6).
        # The build bases among them (issue #191) quote public bodies' circulars and guides, so the file names the ground those words are reused on.
        for name, path in zip(modeltext.input_names(len(args.model_drafts)), args.model_drafts):
            inputs.append(Input(name=name, path=str(path), source="this project's drafts by a language model", licence=DRAFTS_LICENCE,
                                licence_verified=False, reuse_basis=PUBLIC_STATEMENTS, attribution=DRAFTS))
        if args.fact_words:   # the sources' own words beside the facts of the summaries (issue #669): short quotes from the pages each fact names
            inputs.append(Input(name=factwords.INPUT, path=str(args.fact_words), source=factwords.SOURCE, licence=None, licence_verified=False, reuse_basis=PUBLIC_STATEMENTS, attribution=factwords.ATTRIBUTION))
        steps.append(modeltext.run)
        steps.append(kommunebrief.run)  # after service costs: it puts the kommune's figures into the text
        steps.append(rolebrief.run)  # after the law graph, which its quotes are looked up in
        steps.append(serviceideas.run)  # after the service areas, which an idea names
        steps.append(lawsinenglish.run)
        steps.append(eutitles.run)  # after the EU's new acts, whose words it is put beside
        steps.append(groups.run)  # after the law graph and the services, which its words are looked up in
        steps.append(budgetties.run)  # after the state budget, whose titles it checks
        steps.append(perspectives.run)  # after the law graph; SSB's figures come from an input
        inputs.append(Input(name=scenariolaws.CHOICES, path=str(scenariolaws.FILE), source=scenariolaws.SOURCE, licence="Apache-2.0", licence_verified=False, attribution=scenariolaws.ATTRIBUTION))
        steps.append(scenariolaws.run)  # after the law graph, which its words are looked up in
        inputs.append(Input(name=labcases.SOURCES, path=str(labcases.FILE), source=labcases.SOURCE, licence=None, licence_verified=False, reuse_basis=SHORT_QUOTES, attribution=labcases.ATTRIBUTION))
        steps.append(labcases.run)  # after the law graph, which its words are looked up in
        steps.append(decisionsheet.run)  # after the steps with figures: a sheet takes its figures from their tables
        from .steps import circularrequirements

        if read := [path for path in args.model_drafts if circularrequirements.holds(path)]:
            if len(read) > 1:
                raise SystemExit(f"--model-drafts: what was read out of circulars has to stand in one file, not in {len(read)}")
            # What a few circulars ask of a kommune, as two models read them (issue #152): a file of drafts, but the words quoted are the publishers'.
            inputs.append(Input(name=circularrequirements.INPUT, path=str(read[0]), source="circulars_read", licence=None, licence_verified=False, reuse_basis=PUBLIC_STATEMENTS,
                                attribution=circularrequirements.ATTRIBUTION, retrieved_at=circularrequirements.READ_ON, sha256_covers=circularrequirements.COVERS))
            steps.append(circularrequirements.run)
        from .steps import buildingchecklists, prototypes, rulefaults

        if any(buildingchecklists.holds(path) for path in args.model_drafts):
            # DiBK's national checklists for building permits (issue #637). The points are DiBK's words and travel with the code; what each wording names comes
            # with the drafts. No licence was found on the publisher's pages. The owner decided on 21 December 2026 that the lists can be reused and published.
            inputs.append(Input(name=buildingchecklists.INPUT, path=str(POINTS_FILE), source=buildingchecklists.SOURCE, licence=None, licence_verified=False, reuse_basis=PUBLIC_STATEMENTS,
                                attribution=buildingchecklists.ATTRIBUTION, retrieved_at=buildingchecklists.read_on(POINTS_FILE)))
        steps.append(buildingchecklists.run)
        if args.state_budget and args.state_services:
            # What SIM Norge starts from: SSB's figures and the budget are inputs already, the assumptions are among the drafts, and the figures SSB lacks are kept in the repository.
            inputs.append(Input(name=simulator.INPUT, path=str(simulator.FILE), source=simulator.SOURCE, licence=None, licence_verified=False, reuse_basis=OPEN_DOCUMENTS, attribution=simulator.ATTRIBUTION))
            steps.append(simulator.run)  # after the ministries, which put the state budget in its table
        steps.append(prototypes.run)  # after services: a demo is of a service type
        steps.append(rulefaults.run)  # after the law graph, which the words of every finding are looked up in
        inputs.append(Input(name=statedemands.CHANGES, path=str(statedemands.FILE), source=statedemands.SOURCE, licence=None, licence_verified=False, reuse_basis=PUBLIC_STATEMENTS, attribution=statedemands.ATTRIBUTION))
        steps.append(statedemands.run)  # after the law graph, which the sections and the words are looked up in
        steps.append(comingdemands.run)
    if args.model_drafts and args.service_types:
        steps.append(appealrules.run)  # after the services and the references to law that is gone, which its words are held against
    if args.state_services:
        steps.append(serviceuse.run)  # who uses the services, by age: SSB's figures travel in the same file as the ministries'
        steps.append(qualityoflife.run)  # how people say they are doing (issue #1276): the same file; the ties to ministries come with the drafts
    if args.reference_series:
        for held in referenceseries.sources_in(args.reference_series):   # one input for each publisher: each states its own terms, or none
            terms = held["licence"]
            inputs.append(Input(name=referenceseries.INPUT + held["source"], path=str(args.reference_series), source=referenceseries.own.INPUT_SOURCES.get(held["source"], held["source"]), licence=terms["claimed"], licence_verified=terms["verified"],
                                reuse_basis=None if terms["claimed"] else OPEN_DOCUMENTS, attribution=held["attribution"], retrieved_at=held["read_on"],
                                content_sha256=referenceseries.records_sha256(args.reference_series, held["source"]), sha256_covers=referenceseries.COVERS))
    if args.reference_series or args.state_services:
        steps.append(referenceseries.run)  # oil, gas, electricity, fish and minerals year by year: SSB's part travels in the same file as the ministries' figures
    if args.duties:
        steps.append(moreduties.run)  # the word rules read the law graph; the sections a model found come with the drafts
    if args.duties and args.service_types:
        steps.append(dutyservices.run)  # after both lists of candidates and the services: a line names a section on one and services on the other
    if args.model_drafts:
        steps.append(countrybrief.run)  # after every step that finds a duty, a reporting duty or a circular's requirement: it adds them up
        steps.append(ministrybrief.run)
        steps.append(ministrywork.run)  # reads the same file of figures and quotes as the issues
        steps.append(ministryissue.run)  # after the ministries, whose figures and findings it ties each issue to
    if args.service_types:
        steps.append(buildbasis.run)  # after services, KOSTRA functions and rundskriv: it counts what each service has
        steps.append(lifeevents.run)  # after the solutions, the demos, the faults and SSB's counts: a life event reaches them through its services
    if args.graph_accuracy:
        from .steps import accuracy

        # A count this project made once on a drawn sample. The words quoted in it are Lovdata's and the register's; the judgements are an AI
        # session's and unreviewed. It repeats what forms in the register state, so it has the register's terms, as the input ``forms`` has.
        inputs.append(Input(name=accuracy.INPUT, path=str(args.graph_accuracy), source="ogl_ontology.accuracy, on lovdata and brreg-oppgaveregisteret",
                            licence="NLOD-2.0 (not confirmed by the publisher)", licence_verified=False, reuse_basis=OPEN_DOCUMENTS,
                            attribution="Tellingen er prosjektets utkast og er ikke validert. " + LOVDATA + " " + BRREG))
        steps.append(accuracy.run)
    steps.append(comingchanges.run)  # after both duty steps: it says which changes touch a section with a possible duty
    if args.model_drafts:
        steps.append(changetexts.run)  # after the changes it writes about
    if args.repeals:
        steps.append(simplification.run)  # after the references that are gone, the forms and the court's decisions: where the law could be simpler (issue #1267)
    if args.forms:
        steps.append(formcauses.run)  # after the repeals, the origin of the acts and the local regulations: why a stated basis is not found (issue #1273)
    steps.append(rulepower.run)  # who the basis of each regulation lets make it
    steps.append(pastyear.run)  # what changed in the last twelve months, and where each change came from
    if any(i.name == lawstack.INPUT for i in inputs):
        steps.append(lawstack.run)  # every law as one sheet, and how long its sections were after each change
    steps.append(changedsections.run)  # after forms, services and duties: it counts what rests on a changed section
    steps.append(screening.run)  # last: it counts what the steps before it made
    steps.append(modeltext.guard)  # reads the tables of every step: no model text goes past the gate
    build = Build(inputs)
    for step in steps:
        step(build, vars(args))
    try:
        folder = build.write(args.out)
    except BuildFailed as error:
        print(str(error), file=sys.stderr)
        return 1
    result = {"build": folder.name, "folder": str(folder), "tables": {name: len(build.rows(name)) for name in sorted(build.tables)}}
    if args.publish:
        result["published"] = publish(args.out, folder)
    print(json.dumps(result, indent=2))
    return 0


def _load(args: argparse.Namespace) -> int:
    print(load(args.build, args.out))
    return 0


def _export(args: argparse.Namespace) -> int:
    from .export import ExportError, export
    from .tvilling import TvillingError

    try:
        print(json.dumps(export(args.database, args.out, args.site, args.site_url, args.section_history, args.kommune_borders, args.hazard_map, args.earlier_law_versions, args.tvilling_pack), indent=2))
    except (ExportError, TvillingError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


def _history(args: argparse.Namespace) -> int:
    from .api import open_readonly
    from .sectionhistory import Unreadable, advance, fetcher, pack_checksums, reader_checksum, summary

    live = args.live.strip()
    try:
        history, began = advance(open_readonly(args.database), pack_checksums([args.laws, args.forskrifter]), reader_checksum(Path.cwd()), fetcher(live) if live else None, new_site=args.first)
    except Unreadable as error:
        print(f"[history] stopped, so that no earlier wording is lost: {error}", file=sys.stderr)
        return 1
    args.out.write_text(json.dumps(history, ensure_ascii=False, sort_keys=True, separators=(",", ":")), "utf-8")
    print(summary(history, began))
    return 0


def _serve(args: argparse.Namespace) -> int:
    from wsgiref.simple_server import make_server

    from .api import Api
    from .portal import PARTS, served

    api = Api(args.database)
    site = args.site.resolve() if args.site else None
    kinds = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8"}

    def app(environ, start_response):  # the API under /v1, and the portal's own files beside it when --site is given
        path = environ.get("PATH_INFO", "/")
        if site is None or path.startswith("/v1"):
            return api(environ, start_response)
        if path in ("/", "/index.html"):  # the page joined from its parts on each request, so an edit shows at once
            start_response("200 OK", [("Content-Type", kinds[".html"]), ("Cache-Control", "no-cache")])
            return [served(site)[0].encode("utf-8")]
        if path.startswith(f"/{PARTS}/") and (part := served(site)[1].get(path[1:])) is not None:  # what the page fetches when it is opened (issue #1072)
            start_response("200 OK", [("Content-Type", kinds[path[path.rindex("."):]]), ("Cache-Control", "no-cache")])
            return [part.encode("utf-8")]
        target = (site / path.lstrip("/")).resolve()
        if path.endswith("/"):  # a folder's own page, such as demo/<slug>/, as a static host serves it
            target = target / "index.html"
        if site not in target.parents or not target.is_file() or target.suffix not in kinds:
            start_response("404 Not Found", [("Content-Type", "text/plain; charset=utf-8")])
            return [b"not found"]
        start_response("200 OK", [("Content-Type", kinds[target.suffix]), ("Cache-Control", "no-cache")])
        return [target.read_bytes()]

    app.manifest = api.manifest
    with make_server(args.host, args.port, app) as server:  # for a person at a desk; production runs the same app under a WSGI server
        print(f"build {app.manifest['build_id']} on http://{args.host}:{args.port}/v1/openapi.json", file=sys.stderr)
        server.serve_forever()
    return 0


def _page(args: argparse.Namespace) -> int:
    from .portal import page

    text = page(args.site)
    if args.out:
        args.out.write_text(text, "utf-8")
    else:
        sys.stdout.write(text)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ogl_publish", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="make a build from pinned inputs")
    build.add_argument("--corpus-graph", type=Path, required=True, help="the combined law graph (build_corpus_graph.py)")
    build.add_argument("--laws", type=Path, required=True, help="Lovdata's pack of current laws")
    build.add_argument("--forskrifter", type=Path, required=True, help="Lovdata's pack of current central regulations")
    build.add_argument("--forms", type=Path, help="oppgaveregisteret_forms.jsonl from the connector oppgaveregisteret")
    build.add_argument("--form-links", type=Path, help="service_law_links_asserted.jsonl: the forms' stated legal bases, looked up in the packs")
    build.add_argument("--local-regulations", type=Path, help="local_regulations.jsonl from python -m lovtidend local, run on Lovdata's packs of Norsk Lovtidend avd. II")
    build.add_argument("--kor-duties", type=Path, help="kor_duties.jsonl from python -m kor duties")
    build.add_argument("--kor-links", type=Path, help="service_law_links_asserted.jsonl: the legal bases KOR states, looked up in the packs")
    build.add_argument("--law-origin", type=Path, help="law_origin.jsonl from python -m lovtidend origin, run on Lovdata's packs of Norsk Lovtidend avd. I")
    build.add_argument("--court-decisions", type=Path, help="court_decisions.jsonl from python -m domstol decisions")
    build.add_argument("--eu-new-acts", type=Path, help="eu_new_acts.jsonl from python -m eurlex new-acts")
    build.add_argument("--bill-remarks", type=Path, help="bill_remarks.jsonl from python -m kudos bills")
    build.add_argument("--recommendations", type=Path, help="storting_recommendations.jsonl from python -m stortinget recommendations")
    build.add_argument("--law-changes", type=Path, help="law_changes.jsonl from python -m lovtidend changes, run on the same packs; its manifest is read from beside it")
    build.add_argument("--in-force-decrees", type=Path, help="in_force_decrees.jsonl from python -m lovtidend in-force, run on the same packs")
    build.add_argument("--repeals", type=Path, help="repeals.jsonl from python -m lovtidend repeals, run on the same packs; its manifest is read from beside it")
    build.add_argument("--reference-checks", type=Path, help="core/publish/checks/outdated_references.jsonl: rows of the repeals step that somebody has checked against a source (with --repeals)")
    build.add_argument("--law-cases", type=Path, help="the stortinget_law_cases_{session}.jsonl files of python -m stortinget law-cases, put together in one file")
    build.add_argument("--storting-hearings", type=Path, help="the stortinget_hearing_list_{session}.jsonl files of python -m stortinget hearings --list-only, put together in one file")
    build.add_argument("--ministry-consultations", type=Path, help="consultation_feed.jsonl from python -m regjeringen consultation-feed, or consultation_list.jsonl from saved-list; needs --storting-hearings. An empty file means the feed was not read")
    build.add_argument("--service-area-links", type=Path, help="group_links.jsonl from core/ontology/lab/run_kommune_groups.py: sections set next to service areas, unreviewed")
    build.add_argument("--kommune-costs", type=Path, help="kommune_service_costs.jsonl from core/ontology/lab/run_kommune_costs.py: KOSTRA accounts and users per service area")
    build.add_argument("--service-types", type=Path, help="service_types.jsonl from python -m ogl_ontology.services: the service types among the drafts, each with its sections looked up; needs --model-drafts")
    build.add_argument("--service-guides", type=Path, help="helsedirektoratet_guides.jsonl from python -m helsedirektoratet guides: what some of the services are, in the directorate's words")
    build.add_argument("--catalogue-services", type=Path, help="fdk_services.jsonl from python -m public_services fdk: the services in Felles datakatalog")
    build.add_argument("--kostra-functions", type=Path, help="ssb_kostra_function_totals.jsonl from python -m ssb_pxweb function-totals: the whole country's spending per KOSTRA function")
    build.add_argument("--state-budget", type=Path, help="state_budget_lines.jsonl from python -m dfo_statsregnskap appropriations: the state budget by chapter, post and ministry")
    build.add_argument("--storting-budget", type=Path, help="stortinget_decisions_{session}.jsonl from python -m stortinget session, for the budget of the coming year; needs --state-budget")
    build.add_argument("--state-services", type=Path, help="ssb_state_services.jsonl from python -m ssb_pxweb state-services: whom the state's services reach, its staff and the residents by age")
    build.add_argument("--storting-audits", type=Path, help="storting_audits.jsonl from python -m stortinget audits: what Riksrevisjonen found")
    build.add_argument("--regelide-kommune", type=Path, help="regelide_kommune.manifest.json from python -m public_services regelide-kommune, with its two .jsonl files beside it")
    build.add_argument("--form-definitions", type=Path, help="altinn_forms.jsonl from python -m altinn_resources forms: the pages and fields of forms in Altinn")
    build.add_argument("--regelide", type=Path, help="regelide_services.manifest.json from python -m public_services regelide, with its two .jsonl files beside it")
    build.add_argument("--kostra-indicators", type=Path, help="ssb_duty_indicators.jsonl from python -m ssb_pxweb duty-indicators: KOSTRA figures per kommune, set beside the sections they bear on")
    build.add_argument("--duties", type=Path, help="kommune_duty_sections.jsonl from python -m ogl_ontology.duties, run on the same graph")
    build.add_argument("--rundskriv-comments", type=Path, help="helsedirektoratet_commentaries.jsonl from python -m helsedirektoratet commentaries")
    build.add_argument("--udir-guidance", type=Path, help="udir_guidance.jsonl from python -m udir guidance")
    build.add_argument("--nav-guides", type=Path, help="nav_guides.jsonl from python -m nav_no guides")
    build.add_argument("--nav-statements", type=Path, help="nav_statements.jsonl from python -m nav_no statements")
    build.add_argument("--reference-series", type=Path, help="reference_series.jsonl from python -m reference_series: oil, gas, electricity, fish and minerals year by year, with the publishers' own forecasts")
    build.add_argument("--kommune-outlook", type=Path, action="append", help="outlook_{source}.json from python -m kommune_outlook: what a kommune should see coming, such as its preparedness; needs --kommune-costs. May be given more than once")
    build.add_argument("--fact-words", type=Path, help="the file scripts/fact_words.py wrote: the sources' own words for the facts of the summaries that say where the words stand; needs --model-drafts")
    build.add_argument("--link-status", type=Path, help="link_status.jsonl from scripts/link_status.py: what each outside link answered when it was last asked")
    build.add_argument("--bufdir-documents", type=Path, help="bufdir_documents.jsonl from python -m bufdir documents")
    build.add_argument("--bufdir-statements", type=Path, help="bufdir_statements.jsonl from the same run of python -m bufdir documents")
    build.add_argument("--model-drafts", type=Path, action="append", help="a file of texts a language model wrote, one JSON object per line; each is checked by ogl_publish.modeltext, a decision sheet by "
                       "ogl_publish.decisionsheet, a brief of a kommune, of the country or of a ministry by ogl_publish.kommunebrief, a text about a coming change by ogl_publish.steps.changetexts, what was read out of circulars by ogl_publish.steps.circularrequirements, a service type and a chapter tied to one by ogl_publish.steps.services, a section a model found a duty in by ogl_publish.steps.moreduties, and the services that meet a duty by ogl_publish.steps.dutyservices. Can be given more than once")
    build.add_argument("--graph-accuracy", type=Path, help="graph_accuracy.json from core/ontology/lab/run_graph_accuracy.py result: how often the graph is right on a drawn sample")
    build.add_argument("--retrieved-at", help="when the packs were fetched")
    build.add_argument("--out", type=Path, required=True, help="the folder that holds builds")
    build.add_argument("--publish", action="store_true", help="point current.json at the build when it passes")
    build.set_defaults(run=_build)
    loader = commands.add_parser("load", help="make the database file of a build")
    loader.add_argument("build", type=Path)
    loader.add_argument("--out", type=Path, required=True)
    loader.set_defaults(run=_load)
    exporter = commands.add_parser("export", help="write a build as plain files for a static host")
    exporter.add_argument("database", type=Path)
    exporter.add_argument("--out", type=Path, required=True, help="a new, empty folder")
    exporter.add_argument("--site", type=Path, help="the portal's files to put at the top of the folder, for example site/portal")
    exporter.add_argument("--site-url", help="the address the folder is served at; with it the feeds of last changes are written")
    exporter.add_argument("--earlier-law-versions", type=Path, help="earlier_law_versions.json from the connector lexifina; with it a section of the laws in it shows what it said before")
    exporter.add_argument("--hazard-map", type=Path, help="hazard_map.jsonl.gz from the connector hazard_map; with it the page #farekart shows the zones on schools and nursing homes")
    exporter.add_argument("--tvilling-pack", type=Path, help="a folder with pack.json: what /tvilling/ shows from sources outside the build; without it that page is published and says what is missing")
    exporter.add_argument("--kommune-borders", type=Path, help="kommunegrenser.json from the connector kartverket; with it the page can find the reader's kommune from the place")
    exporter.add_argument("--section-history", type=Path, help="the file python -m ogl_publish history wrote: the earlier wordings of sections")
    exporter.set_defaults(run=_export)
    keeper = commands.add_parser("history", help="carry over what sections said before they changed, from the site that is live (issue #466); run from the repository")
    keeper.add_argument("database", type=Path, help="the new build, loaded")
    keeper.add_argument("--laws", type=Path, required=True)
    keeper.add_argument("--forskrifter", type=Path, required=True)
    keeper.add_argument("--live", default="", help="the address of the site that is live; without it the history begins empty")
    keeper.add_argument("--first", action="store_true", help="this is the first build to a new site: go on when the address has no build yet")
    keeper.add_argument("--out", type=Path, required=True, help="the file to write")
    keeper.set_defaults(run=_history)
    joiner = commands.add_parser("page", help="write the portal page joined from its parts in site/portal/src (issue #179)")
    joiner.add_argument("--site", type=Path, default=Path("site/portal"), help="the portal's folder, with its parts in src/")
    joiner.add_argument("--out", type=Path, help="the file to write; without it the page goes to standard output")
    joiner.set_defaults(run=_page)
    serve = commands.add_parser("serve", help="answer from a database file on this machine")
    serve.add_argument("database", type=Path)
    serve.add_argument("--site", type=Path, help="a folder of the portal's files to serve beside the API, for example site/portal")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.set_defaults(run=_serve)
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    raise SystemExit(main())
