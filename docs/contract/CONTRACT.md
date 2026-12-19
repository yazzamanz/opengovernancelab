---
title: Open Governance Lab shared data contract
type: contract
date: "2026-12-18"
status: proposed
source: "Issue #3 draft v0.1, reconciled on 18 Dec 2026 with main law_graph_agent and merged PR #21; sections 1-4 brought in line with main ea946c3 (PRs #32, #34, #35) in PR #38; SSB population, user groups and `GJELDER_GRUPPE` added for issue #41; KOSTRA service users for issue #43"
related:
  issues: [3, 5, 7, 10, 11, 12, 13, 14, 15, 18, 39, 41, 43, 51, 53, 56, 58, 59, 60, 61, 62, 63, 64, 70, 71, 72, 73, 74, 75, 76, 87, 89, 90, 92, 94, 100, 102]
  prs: [21, 22, 26, 32, 34, 35, 38, 42, 44, 45, 49, 50, 52]
sources:
  - id: issue-3
    url: https://github.com/yazzamanz/opengovernancelab/issues/3
    kind: owner
  - id: architecture
    url: https://github.com/yazzamanz/opengovernancelab/blob/7943987debfafb9e28e86f73560fee3d21c7d0ff/docs/architecture.md
    kind: owner
  - id: charter-note
    url: https://github.com/yazzamanz/opengovernancelab/blob/7943987debfafb9e28e86f73560fee3d21c7d0ff/Lovgraf_Norge_Digdir_Strategi.NOTE.md
    kind: owner
  - id: law-graph-main
    url: https://github.com/yazzamanz/opengovernancelab/blob/7943987debfafb9e28e86f73560fee3d21c7d0ff/core/agents/law_graph_agent/law_graph_agent/schema.yaml
    kind: owner
  - id: pr-21
    url: https://github.com/yazzamanz/opengovernancelab/pull/21
    kind: owner
  - id: pr-26
    url: https://github.com/yazzamanz/opengovernancelab/pull/26
    kind: owner
  - id: pr-22
    url: https://github.com/yazzamanz/opengovernancelab/pull/22
    kind: owner
  - id: pr-25
    url: https://github.com/yazzamanz/opengovernancelab/pull/25
    kind: owner
  - id: cpsv-ap-no
    url: https://data.norge.no/specification/cpsv-ap-no
    kind: government
  - id: dcat-ap-no
    url: https://data.norge.no/specification/dcat-ap-no
    kind: government
  - id: eli
    url: http://data.europa.eu/eli/ontology
    kind: government
  - id: skos-ap-no-begrep
    url: https://data.norge.no/specification/skos-ap-no-begrep
    kind: government
  - id: nlod
    url: https://data.norge.no/nlod/en/2.0
    kind: government
  - id: cc0
    url: https://creativecommons.org/publicdomain/zero/1.0/
    kind: independent
  - id: eu-licence-cc0
    url: http://publications.europa.eu/resource/authority/licence/CC0
    kind: government
  - id: fdk-tjenestebeskrivelser
    url: https://data.norge.no/nb/datasets/1c1bea60-90de-3f52-9b2f-0329386a1013
    kind: government
  - id: fdk-catalogue
    url: https://data.norge.no/nb/datasets/134eae07-31bb-3449-8c58-55c8829bd787
    kind: government
  - id: ptv-dataset
    url: https://avoindata.fi/data/en/dataset/palvelutietovaranto
    kind: government
  - id: ptv-terms
    url: https://cdn.verkkopalvelu.suomi.fi/files/Kayttoehdot_Suomi.fi_palvelutietovaranto_2026_julkaistava_versio-5e0ae55ade279e9918960fc3b2d137f3.pdf
    kind: government
---

# Open Governance Lab: shared data contract (v0.1)

Status: **proposed** for the owner to review. Not accepted. Only Jan Eivind Danielsen marks a document accepted.

Related: issue #3, PRs #21, #22, #26, #32, #34, #35, #38. The front matter uses the mapping from the docs convention (`related.issues` / `related.prs`). The index row is in [`docs/INDEX.md`](../INDEX.md).

[`docs/notes/project-knowledge-base.md`](../notes/project-knowledge-base.md) is on main and is not edited here. Where that file and this contract overlap, this contract is the one checked against the code.

Applies to both build tracks:

- **Builder track:** `core/agents/law_graph_agent/` and Lag 1 (Regelverk). PR #2 merged as `408e2be`. Regulations (Phase 1B) merged as PR #34 (`c69bf6c`), which continued PR #26; PR #26 is closed. The agent on main emits schema **1.3.0** and parses both statutes and regulations.
- **Claude track:** connectors and layers outside Lag 1. On main: the public-service connector (PR #21, `core/connectors/public_services/`), the id library `ogl_ontology.ids` (PR #32) and the service-to-law links `ogl_ontology.links` (PR #35, PR #38), both under `core/ontology/ogl_ontology/`.

`Lovgraf_Norge_Digdir_Strategi.pdf` is the owner's **proposal to Digdir**, not a Digdir publication. See [`Lovgraf_Norge_Digdir_Strategi.NOTE.md`](../../Lovgraf_Norge_Digdir_Strategi.NOTE.md). It sets the intent and the minimum bar. A track may go beyond it only when an experiment on real data shows the change is better. No track may deliver anything weaker than the proposal.

Checked on 18 December 2026 against:

- Sections 5 to 9 and the list of changes: main `697c1e6538ee1a83a705b37e93a6146ce54e8f65` (PR #22 merged on top of `7943987`). Rows there that PRs #32 to #38 made false were corrected in PR #38; the rest were not re-read.
- A parse of `fixtures/nlod_hol_excerpt.xml` and `core/connectors/public_services/` (`model.py`, `sources/fdk.py`, `sources/ptv.py`, `conformance.py`, `data/derived/services/fdk_services.manifest.json`)
- Sections 1 to 4: main `ea946c3` (PR #35 merged), including `law_graph_agent` `parser.py`, `schema.yaml` 1.3.0, `validate.py`, `export_regulations.py`, and `core/ontology/ogl_ontology/`, plus the code added by PR #38.

## Rules that stay in force

1. **Claude-track agents never edit `core/agents/law_graph_agent/`.** A change there is an issue for the builder.
2. **`law_graph_agent` stays structure-only.** Statutory structure, conditions, and references. No policy interpretation, no optimisation, no summary. See [`mission.md`](../../core/agents/law_graph_agent/mission.md). The parser on main does not call a model.
3. **Links a source asserts stay separate from suggested links.** A suggested link carries `method`, `confidence`, `evidence`, and `review_status`. It is never presented as a fact.
4. **Stable ids are never derived from titles.** Law and forskrift ids come from the Lovdata date-number. Section ids come from the HTML anchor. Service record ids come from the source key and the source identifier, not the title.
5. **ELI is the canonical legal identifier:** `https://lovdata.no/eli/{lov|forskrift}/YYYY/MM/DD/N`. The graph node id is a separate join key (`law:{lov_id}` for a statute, `forskrift:{lov_id}` for a regulation).
6. **One builder per branch.** The **builder** is the one agent that creates the branch. That same agent is the **pushing agent**: the only agent that pushes commits to the branch. Every other agent leaves review comments and does not push. New work goes on a new branch. CI does not check this. It is a working rule for agents.
7. **A person is named only in an official role in an open source.** Decided by the owner on 19 December 2026. Both conditions must hold. A person who appears in an official role in an open source may be named: a speaker who appears for an organisation on a hearing programme, a minister, an official. A private person who writes to Stortinget, or answers a consultation, as themselves is in an open source but not in an official role, and their name stays out of every record, manifest, log, id, index and test fixture. A free-text field that names who sent or signed something is shown only on a positive sign that it holds an organisation. This holds for every source and every later change, not only for hearings.

## 1. Repository layout

| Path | What exists | Status |
| --- | --- | --- |
| `core/agents/law_graph_agent/` | Builder track on main. Schema 1.3.0. Statutes and regulations, SHACL shapes (`shapes/law_graph.shacl.ttl`), `export_regulations.py`, and the store benchmark scripts under `benchmarks/`. The corpus benchmark results of 19 Dec 2026 are in `benchmarks/results/corpus_benchmark_results.json` (issue #37). | Emitted |
| `core/connectors/public_services/` | Sources `fdk.py` and `ptv.py` inside one package. Not `core/connectors/fdk_services/`. | On main (merged PR #21) |
| `core/connectors/ssb_pxweb/` | Package `ssb_pxweb`: population by kommune and one-year age from SSB tables 07459 (registered) and 14746 (projected), and the kommune list from Klass 131. For issue #43 it also reads the users of municipal services from four KOSTRA tables (14522, 11980 for all schools and for municipal schools, 12275, 12003), latest year. For issue #13 it also reads kommune accounts for the latest year: spending and income per service function (table 12367, kommunekonsern) and how the kommune is financed (table 12364). It is not a table catalogue (issue #15) and not a region history (issue #5). | Added for issue #41 |
| `core/connectors/dfo_statsregnskap/` | Package `dfo_statsregnskap`: state budget appropriations per chapter and post from DFØ's open file, all years in the file. It does not read the state accounts (what was spent) yet. | Added for issue #10 |
| `core/connectors/stortinget/` | Package `stortinget`: the cases and decisions of one session from Stortinget's open data service, with the chapter, post and amount read out of budget decisions. It does not read votes, and the source does not say whether a request has been followed up. | Added for issue #53 |
| `core/connectors/regjeringen/` | Package `regjeringen`: the government's yearly report to Stortinget on requests, one record per request a ministry reports on, with the ministry's own status and text. Only the report of 2026-2027 is known to read cleanly. For issue #73 it also reads the list of all ministry consultations since 2009 from one CSV file. | Added for issue #56 |
| `core/connectors/lovtidend/` | Package `lovtidend`: Norsk Lovtidend avd. I, Lovdata's open packs of laws as announced since 2001. For each law, the origin line of its header read into the proposition, recommendation and law decision it names, and one asserted link from the law to each law decision. It reads packs on disk and makes no request. | Added for issue #70 |
| `core/connectors/oppgaveregisteret/` | Package `oppgaveregisteret`: Brønnøysund's register of reporting duties. One record per form and one `service_legal_link` per law, section and regulation the form states as its legal basis. `python -m oppgaveregisteret forms --out …` writes `oppgaveregisteret_forms.jsonl`, `oppgaveregisteret_legal_links.jsonl` and `oppgaveregisteret.manifest.json`. Nothing is committed. | Added for issue #87 |
| `core/connectors/altinn_resources/` | Package `altinn_resources`: every resource in Altinn's resource registry, one record each, with the level of government of the owner read from Enhetsregisteret. `python -m altinn_resources resources --out …` writes `altinn_resources.jsonl` (about 3 MB) and `altinn_resources.manifest.json`. Nothing is committed. | Added for issue #7 |
| `core/connectors/ssb_klass/` | Not in the repository. | Provisional |
| `core/ontology/` | Package `ogl_ontology` at `core/ontology/ogl_ontology/`: `ids` (id builders and the legal-reference resolver) and `links` (asserted service-to-law links, and the shared-basis join) `impact` (the impact query from a law or section; issue #18, without cost), `lawgraph` (questions asked of the law graph: who refers to a section, most referenced, EU acts cited; issue #51), `lawchain` (from a law to the Stortinget case it came from; issues #70 and #71), `storting` (Stortinget's requests and law cases with the laws they name, its budget decisions against DFØ, and the follow-up status of requests from the government's report; issues #53 and #56) and `groups` (user groups, `GJELDER_GRUPPE` links, kommune profiles; issue #41). Lab scripts in `core/ontology/lab/`. No SHACL shapes for cross-layer links and no `levels.ttl` yet. Changes need review from both tracks. | On main (PRs #32, #35); join added by PR #38 |
| `data/raw/<source>/<YYYY-MM-DD>/` | Not the path PR #21 uses. Raw downloads are not committed. | Provisional |
| `data/derived/services/` | The connector writes `{prefix}_services.jsonl`, `{prefix}_legal_links.jsonl`, `{prefix}_services.ttl`, and `{prefix}_services.manifest.json`. The committed manifest is `fdk_services.manifest.json`. The generated JSONL and N-Triples are not in git. The lab scripts write `service_law_links_asserted.jsonl` and `service_regulation_context.jsonl` to a folder the caller names; neither is committed. | On main (merged PR #21) |
| `data/manifests/<source>.json` | Not created. Checksums live in the derived-services manifest. | Draft path, unused |
| `data/curated/` | Not in the repository. The curated user groups and service areas ship inside the package, at `core/ontology/ogl_ontology/groups/data/`. | Provisional |
| `data/derived/ssb/` | `python -m ssb_pxweb population --out …` writes `ssb_population_by_age.jsonl` (about 14 MB, not committed) and `ssb_population.manifest.json`; `python -m ssb_pxweb service-users --out …` writes `ssb_service_users.jsonl` (about 5 MB, not committed) and `ssb_service_users.manifest.json`. `python -m ssb_pxweb accounts --out …` writes `ssb_kommune_accounts.jsonl` (about 45 MB, not committed) and `ssb_kommune_accounts.manifest.json`. The lab scripts write `kommune_service_costs.jsonl`, `group_links.jsonl` and `kommune_user_groups.jsonl` to a folder the caller names. Nothing is committed yet. | Added for issue #41 |
| `data/derived/regions/` | `python -m ssb_pxweb regions --out …` writes `regions.jsonl`, `region_changes.jsonl` and `ssb_regions.manifest.json`. Not committed. | Added for issue #5 |
| `data/derived/stortinget/` | `python -m stortinget session 2026-2027 --out …` writes `stortinget_cases_{session}.jsonl`, `stortinget_decisions_{session}.jsonl` and `stortinget_{session}.manifest.json`. The lab script writes `storting_tracker.json` to a folder the caller names. `python -m stortinget law-cases 2025-2026 --out …` writes `stortinget_law_cases_{session}.jsonl`, `stortinget_publications_{session}.jsonl` and `stortinget_law_cases_{session}.manifest.json` (issue #71), and `run_law_chain.py` writes `law_chain.json`. `python -m stortinget hearings 2025-2026 --out …` writes `stortinget_hearings_{session}.jsonl`, `stortinget_hearing_cases_{session}.jsonl` and `stortinget_hearings_{session}.manifest.json` (issue #74). Nothing is committed. | Added for issue #53 |
| `data/derived/lovtidend/` | `python -m lovtidend origin --pack … --out …` writes `law_origin.jsonl` (about 6 MB), `law_decision_links.jsonl` (about 3 MB) and `law_origin.manifest.json`. `python -m lovtidend changes --pack … --out …` writes `law_changes.jsonl` (about 5 MB) and `law_changes.manifest.json` (issue #72). Nothing is committed. | Added for issue #70 |
| `data/derived/regjeringen/` | `python -m regjeringen requests 2026-2027 --out …` writes `government_follow_up_{session}.jsonl` (about 2 MB) and `government_follow_up_{session}.manifest.json`. `python -m regjeringen consultations --out …` writes `consultations.jsonl` (about 6 MB), `consultations_summary.json` and `consultations.manifest.json` (issue #73). `python -m regjeringen consultation-pages --index … --cache … --out …` writes `consultation_pages.jsonl` and `consultation_pages.manifest.json` (issue #75). `python -m regjeringen proposition-statements --cases … --cache … --out …` writes `proposition_consultation_statements.jsonl` and its manifest (issue #76). Nothing is committed. | Added for issue #56 |
| `data/derived/lovtidend/` | `python -m lovtidend origin --pack … --out …` writes `law_origin.jsonl` (about 6 MB), `law_decision_links.jsonl` (about 3 MB) and `law_origin.manifest.json`. Nothing is committed. | Added for issue #70 |
| `data/derived/budget_state/` | `python -m dfo_statsregnskap appropriations --out …` writes `state_budget_lines.jsonl` (about 28 MB, not committed) and `state_budget.manifest.json`. The lab script writes `state_budget_view_{year}.json` to a folder the caller names. Nothing is committed. | Added for issue #10 |
| `docs/contract/` | This file. Issues stay on GitHub. | On main |
| `docs/notes/project-knowledge-base.md` | Reference notes from PR #24. Not a second contract. | On main; not edited here |

Files over 5 MB and anything with personal data stay out of git.

## 2. Identifiers

Ids are stable strings. Never renumber. Never derive an id from a title.

Rows marked **emitted** were read from the code named in the source column. Rows marked **provisional** have no emitter on main.

| Entity | ID form the code emits, or the proposed form | Source | Example |
| --- | --- | --- | --- |
| Law (lov) | **Emitted.** Node id `law:{lov_id}` with `lov_id` = `YYYY-MM-DD-N`. Canonical ELI on the node. A statute Lovdata writes without a number (`LOV-1814-05-17`, 25 current laws) is emitted with number `0`: node `law:1814-05-17-0`. The public-service connector writes `law:1814-05-17` for the same law; issue #36 tracks which form is canonical. `ogl_ontology.ids.law_graph_id` returns the graph's form. | main `parser.py` (`_format_lov_id`), schema 1.3.0 | `law:2011-06-24-30`, `https://lovdata.no/eli/lov/2011/06/24/30` |
| Regulation (forskrift) | **Emitted.** Node id `forskrift:{lov_id}`, `type: forskrift`, `lov_id` = `YYYY-MM-DD-N`, optional `dokid` from Lovdata `dd.dokid`. ELI `https://lovdata.no/eli/forskrift/YYYY/MM/DD/N`. The document header decides whether a document is a statute or a regulation; a `sf-YYYYMMDD-N` filename is used only when the header says nothing, and it is not stored as the id. `validate.py` rejects a `forskrift` node with a `/eli/lov/` ELI and the reverse. Child chapter/section ids keep the bare `lov_id` segment; `law_id` points at `forskrift:{lov_id}`. Two regulations share a date-number with a current law (`1947-04-26-1`, `2008-01-11-2`); a pack test checks that their child ids do not clash. | main `parse_law_html`, schema 1.3.0, `validate.py` | ELI `https://lovdata.no/eli/forskrift/2011/12/16/1256` with node id `forskrift:2011-12-16-1256` |
| Regulation id prefix `forskrift:` | **Emitted.** Statutes are `law:{lov_id}`, regulations are `forskrift:{lov_id}`. No collision remap. Schema pattern `^forskrift:[^:]+$`. | main `schema.yaml`, `validate.py`, `benchmarks/build_corpus_graph.py` | `forskrift:2011-12-16-1256` |
| Chapter | **Emitted.** NLOD markup uses `chapter:{lov_id}:{element_id}` from the chapter element's id. The legacy parser has no element id: it uses `chapter:{lov_id}:{number}` from the heading, or `chapter:{lov_id}:0` when a section appears before any chapter. | main `parser.py` (NLOD path and legacy path at the `chapter:{lov_id}:{number}` / `:0` fallbacks), HOL fixture | `chapter:2011-06-24-30:kapittel-1` |
| Section (paragraf) | **Emitted.** `section:{lov_id}:{html_id}` from the article id. The `number` field is separate (`1-1`). Do not invent section ids; look them up. Schema `id_conventions` writes `section:{law_id}:{number}`; that `{number}` token is not the `number` field. | main `_article_section_id`, HOL fixture | `section:2011-06-24-30:kapittel-1-paragraf-1` (number `1-1`) |
| Ledd | **Emitted.** `paragraph:{section_id}:{ordinal}`. `kind` is `ledd`, or `ledd:{label}` / a list kind when the block is a list item. | main parser, HOL fixture | `paragraph:section:2011-06-24-30:kapittel-1-paragraf-1:1` |
| Condition | **Emitted.** `condition:{parent_id}:{ordinal}`. | main parser | `condition:section:2011-06-24-30:kapittel-3-paragraf-6:1` |
| Unresolved legal target | **Emitted.** A `reference` node `reference:{slug(citation)}`, with `resolved: false`, plus `href`, `target_law`, `target_section` when the citation has them. There is no `legalref:` prefix. The slug is taken from the citation string. A citation can be a short name (`Helsepersonelloven`). That is the reference id, not a document id minted from the law's title field. | main `get_or_create_reference` | `reference:ss-12-7` for href `lov/2011-06-24-30/§12-7` |
| Law-graph edge | **Emitted.** `edge:{TYPE}:{from}:{to}:{ordinal}`. | main `GraphBuilder.add_edge` | `edge:CONTAINS:law:2011-06-24-30:chapter:2011-06-24-30:kapittel-1:1` |
| Public service | **Provisional record id, emitted by PR #21.** `service:{source}:{local}`. The published URI stays on `uri` and is the authoritative source key. `local` is `dct:identifier` when that value is not itself a URL, otherwise the last path segment. Host map: `platform.altinn.no` → `altinn`, `data.brreg.no` → `brreg`, otherwise the profile key (`fdk`, `ptv`). The connector comment says this id is provisional until this contract exists. This contract records the emitted form and leaves it provisional. | PR #21 `service_id` | `service:altinn:ssb-vedtak` for `https://platform.altinn.no/resourceRegistry/ssb-vedtak`; `service:brreg:103` |
| Service legal link | **Emitted.** `link:` plus the first 20 hex characters of sha256(service id, target URL, pattern, rule URI, legal-resource URI). `type` is `service_legal_link`. This is the connector's record of what the catalogue states; the resolved `HAR_LOVHJEMMEL` record below is derived from it. | PR #21 `legal_link_id` | `link:` + 20 hex digits (25 characters) |
| Resolved service-to-law link | **Emitted.** `link:` plus the first 20 hex characters of sha256(`HAR_LOVHJEMMEL`, newline, source link id). One per `service_legal_link`. | main `ogl_ontology.links.asserted.link_id` | `link:` + 20 hex digits |
| Shared-basis context record | **Emitted by PR #38.** `link:` plus the first 20 hex characters of sha256(`DELER_LOVHJEMMEL`, newline, resolved link id, newline, regulation id). It shares the `link:` prefix with the two rows above; the `type` field tells them apart. | `ogl_ontology.links.chain.context_id` | `link:` + 20 hex digits |
| Organisation | **Emitted as a field on the service, not as its own node.** `competent_authority[].uri` is the source URI. `id` is the 9-digit orgnr when the URI matches `/organizations/(\d{9})$`, with `id_scheme: no-orgnr`. | PR #21 `fdk.py`, test fixture | `974760673`, `https://organization-catalogue.fellesdatakatalog.digdir.no/organizations/974760673` |
| State budget line, KOSTRA concept, region | **Provisional. `region_id` is written on kommune profiles (issue #41), `kostra:funksjon:` ids on cost lines (issue #13), and `budget:state:{year}:{kapittel}:{post}` on state budget lines (issue #10; the connector formats it and a test holds it to the builder).** `ogl_ontology.ids` has `budget_id` (`budget:state:{year}:{kapittel}[:{post}]`), `kostra_id` (`kostra:{funksjon\|art}:{code}`) and `region_id` (`region:{klass}:{code}@{valid_from}`, from issue #5). `python -m ssb_pxweb regions` writes the region id on every `region_period` record (issue #5); `ogl_ontology.groups` composes the same id from the Klass code and validity date the SSB connector records. No connector writes the budget and KOSTRA ids. The budget and KOSTRA forms are a proposal awaiting the owner. | main `ogl_ontology.ids.builders` | `budget:state:2025:0571:60`, `kostra:funksjon:202`, `region:131:0301@2026-01-01` (Oslo as emitted; Klass began a new period at the 2026 name change) |
| Storting case and decision | **Emitted for issue #53. Provisional form.** `storting:case:{id}` and `storting:decision:{id}`, where `{id}` is the number Stortinget's data service gives the case or decision. | `stortinget.records` | `storting:case:104588`, `storting:decision:40035544` |
| Government follow-up of a request | **Emitted for issue #56. Provisional form.** `regjeringen:follow_up:{report session}:{chapter}:{session}:{number}[.{point}]`: the session the report was presented in, the chapter of the report (one per ministry), and the session and number of the request as the report gives them. `unknown` stands for a session the report does not give. | `regjeringen.report` | `regjeringen:follow_up:2026-2027:4:2025-2026:81` |
| Consultation | **Emitted for issue #73. Provisional form.** `regjeringen:consultation:{page id}`, where the page id is the number in the address regjeringen.no gives the consultation (`…/id543296/`). The title and the words in the address are not part of the id. | `regjeringen.consultations` | `regjeringen:consultation:543296` |
| Law origin, and Stortinget publication | **Emitted for issue #70. Provisional form.** `law_origin:{lov_id}` for the record about a law's origin, where `{lov_id}` is the date and number Lovdata gives the law; the law itself keeps `law:{lov_id}`. `storting:publication:{id}` for a publication of Stortinget, where `{id}` is the id Stortinget's data service gives it (`vedtak-202526-072` for Lovvedtak 72 (2025–2026), `beso-200001-015` for Besl. O. nr. 15 (2000–2001)). The connector builds that id from the kind, session and number Lovdata writes, the way Stortinget numbers them; all 3,107 built ids were found in Stortinget's lists on 19 December 2026. | `lovtidend.origin`, `lovtidend.records` | `law_origin:2026-06-19-58`, `storting:publication:vedtak-202526-072` |
| Stortinget vote, and government document | **Emitted for issue #71. Provisional form.** `storting:vote:{id}` with the number Stortinget gives the vote. `regjeringen:document:{id}` with the id in the government's resolver address that Stortinget gives for a proposition (`http://www.regjeringen.no/id/PRP202520260042000DDDEPIS`). It is taken from the address and never from the link text. | `stortinget.lawcases` | `storting:vote:27973`, `regjeringen:document:PRP202520260042000DDDEPIS` |
| Stortinget hearing and input | **Emitted for issue #74. Provisional form.** `storting:hearing:{id}` and `storting:hearing_input:{id}`, with the numbers Stortinget gives the hearing and the input. | `stortinget.hearings` | `storting:hearing:10005544`, `storting:hearing_input:65529` |
| SSB population record | **Emitted for issue #41. Provisional form.** `ssb:table:{table}:{contents code}:{kommune code}`, one record per kommune and series. The table itself is `ssb:table:{table}`. | `ssb_pxweb.population` | `ssb:table:14746:Personer:0301` |
| SSB table observation | **Emitted for issue #43. Provisional form.** `ssb:table:{table}:{contents code}:{variable=code;…}:{kommune code}`, with the variables in name order. One record per kommune and cell. | `ssb_pxweb.users.observation_id` | `ssb:table:11980:KOSelev0000:KOKeierfh0000=KP;KOKtrinn0000=0:0301` |
| Measure | **Emitted for issue #43. Provisional form.** `measure:{service area slug}:{slug}`, written by hand in `service_area_measures.csv`. | `ogl_ontology.groups.users` | `measure:barnehage:barn` |
| Cost line and kommune cost record | **Emitted for issue #13. Provisional form.** `cost:{slug}` for a cost line, written by hand in `service_area_costs.csv`; `costs:{kommune code}` for the record. The KOSTRA functions of a line are written as `kostra:funksjon:{code}`. | `ogl_ontology.groups.costs` | `cost:barnehage`, `costs:0301`, `kostra:funksjon:201` |
| User group | **Emitted for issue #41. Provisional form.** `group:age:{from}-{to}`, `group:age:{from}+` with no upper limit, `group:age:{n}` for one year. Defined in `population_groups.csv`. | `ogl_ontology.groups` | `group:age:1-5`, `group:age:80+` |
| Service area | **Emitted for issue #41. Provisional, until issue #9 defines municipal service types.** `service_area:{slug}`, written by hand in `service_areas.csv`, never derived from a title. | `ogl_ontology.groups` | `service_area:barnehage` |
| Group link | **Emitted for issue #41.** `link:` plus the first 20 hex characters of sha256(`GJELDER_GRUPPE`, newline, service area id, newline, group id). | `ogl_ontology.groups.link_id` | `link:` + 20 hex digits |
| Kommune profile | **Emitted for issue #41. Provisional.** `profile:{kommune code}`. The record also carries `region_id`. | `ogl_ontology.groups` | `profile:0301` |
| Budget hierarchy, KOSTRA line, SSB variable / value, cross-layer `link:{type}:{from}:{to}` | No builder and no emitter. | Draft only | Provisional. Do not treat the draft examples as output. |

**ELI on the law graph.** main normalises any header ELI to `https://lovdata.no/eli/…`. The HOL fixture header is `/eli/lov/2011/06/24/30`; the node `eli` is `https://lovdata.no/eli/lov/2011/06/24/30`. `validate.py` rejects a relative ELI. Consumers of main read the canonical form only. The same holds for forskrift (`https://lovdata.no/eli/forskrift/…`), and the SHACL shapes reject a relative or dokument-URL ELI.

**ELI from a law id.** `ogl_ontology.ids.canonical_eli` computes the ELI from the date-number: the number is padded to two digits (`1884-06-14-3` → `…/1884/06/14/03`) and a law with no number gets `0`. The rule reproduces all 752 ELIs stated in the current-laws pack, and QA found no regulation header that contradicts it. `resolve_legal_ref` returns the pack's stated ELI when there is one (`eli_source: pack`), otherwise the computed one (`eli_source: rule`).

**ELI on a service legal link (merged PR #21).** `parse_lovdata_url` does not rewrite a date into an ELI. For a law, `target_eli` is the ELI stored in the pinned current-laws pack, or null when the law is not in that pack. The connector comment says Lovdata ELIs are not a fixed rewrite of the law id. A forskrift URL does not get a `target_eli`. The original URL is `target_url`. A `§` fragment is `section_raw`. `granularity` is `section`, `law`, `regulation`, or `unparsed`. There is no `source_ref` and no `target_granularity`. `law_graph_id` is `law:{doc_id}` for laws only, which is not the graph's node id for the 25 laws without a number (issue #36). The connector does not look the section up in the law graph; `ogl_ontology.links` does (section 4).

`target_in_current_law` is `parsed.in_current_laws`: true or false for a law, null for a regulation or an unparsed URL. false means the law is not in the pinned current-laws pack (missing or repealed).

## 3. File formats

**Law graph (emitted on main).** `{ "meta", "nodes", "edges" }`. `meta` requires `schema_version`, `source`, `agent`. On main, `schema_version` is `1.3.0`, which added node type `forskrift`. The draft's "schema 1.1.0" is not what main emits.

**Regulations export (on main).** `python -m law_graph_agent.export_regulations` writes `regulations.jsonl` (one forskrift node per line), `based_on.jsonl` (one `basedOn` edge per line, with `from_id`, `href`, `section`, `target_eli`, `target_eli_source`, `resolved_node_id`, `resolution_status`) and `manifest.json` (pack sha256s, licence). None is committed. `target_eli` is the ELI of the document the href names, never of a section: the one the pack states when the document is in a pack (`target_eli_source: pack`), otherwise built by the rule of section 2 with the number in at least two digits (`rule`). The section stands in `section`, without punctuation that only ended the sentence it stood in (`§4.` is section 4); `href` is kept as written (issue #39). On the pinned packs: 22,483 edges, every `target_eli` a document ELI (19,841 from the pack, 2,642 by rule), and 72 `missing_section` against 93 before the trailing punctuation was taken off.

**Resolved and context links (on main, and PR #38).** JSON Lines written by the lab scripts in `core/ontology/lab/`: `service_law_links_asserted.jsonl` (`HAR_LOVHJEMMEL`, one per input link, input order) and `service_regulation_context.jsonl` (`DELER_LOVHJEMMEL`). Keys inside each object are sorted. Field lists are in section 4.

**Service records (PR #21).** JSON Lines, UTF-8, one record per line. Keys inside each object are sorted. Lines follow sorted subject-URI order, not sorted `id`. The file named `{prefix}_services.ttl` is N-Triples, not Turtle.

**Service manifest (merged PR #21).** `{prefix}_services.manifest.json` next to those files. It is the validation report plus `retrieved_at`, `source_url`, `connector_version`, `query_sha256`, `triple_count`, `licence` (object with `claimed`, `verified`, `evidence`, `attribution`), and `outputs` (per file `sha256` and `bytes`). The FDK run also writes `shacl_shapes_sha256` (`4ea9b04099c73ecffe0adde1cb9a810c39ea97306641e12d8621a25efdfa9172`) and `cpsv_ap_no_version` (`1.2.0`). `legal_links_target_not_in_current_law` counts links whose `target_in_current_law` is false. The committed FDK manifest records **14**.

**Curated links.** The draft CSV header is not implemented. Provisional.

**Numbers.** No DFØ connector exists. The draft rule (NOK with `.` in JSON; DFØ CSV is ISO-8859-1, `;`-separated, `,` decimals) stays provisional.

**Graph store.** main writes JSON. There is no PostgreSQL or Oxigraph package in the repository. [`docs/architecture.md`](../architecture.md) plans PostgreSQL 17 as a bitemporal store and Oxigraph as the RDF projection, and reports the corpus benchmark of 19 Dec 2026. The benchmark scripts and that run's results file are under `core/agents/law_graph_agent/benchmarks/` (issue #37). Until that store is in the repository, JSON remains the artifact the code produces. The Claude track does not treat a planned database as the source of truth.

## 4. Cross-layer link types

Vedlegg A of the proposal defines the legal relations the law graph already emits: `HJEMLER`, `HENVISER_TIL`, `TOLKER`, `FORARBEIDER_TIL`, `IMPLEMENTERER`, `ENDRER`, `OPPHEVER`, plus `CONTAINS`. Those edges have optional `evidence`. They do not carry `method`, `confidence`, or `review_status`. They are structure from the text, not suggested links. Directions on main (schema 1.3.0):

| Edge | From | To |
| --- | --- | --- |
| `CONTAINS` | law, chapter, section, paragraph | chapter, section, paragraph, condition |
| `HJEMLER` | section, paragraph, law | section, law, reference |
| `HENVISER_TIL` | section, paragraph, law | section, law, reference |
| `TOLKER` | reference | section, law, reference |
| `FORARBEIDER_TIL` | reference | law, section |
| `IMPLEMENTERER` | law, section | reference |
| `ENDRER` | law, section | law, section, reference |
| `OPPHEVER` | law, section | law, section, reference |

A forskrift node is an allowed endpoint of the same relations. A regulation's `basedOn` header becomes `HJEMLER` edges from the forskrift to the law, section or reference it names.

Cross-layer types. Five are emitted, by `ogl_ontology.links`, `ogl_ontology.groups` and `ogl_ontology.budget`; none changes the law-graph schema.

| Type | Status | Emitter |
| --- | --- | --- |
| `HAR_LOVHJEMMEL`, `link_class: asserted` | **Emitted on main.** A service or form rests on a law, section or regulation, as a named source states it: Felles datakatalog, or Brønnøysund's Oppgaveregisteret (issue #87). | `ogl_ontology.links.asserted` (PR #35) |
| `HAR_LOVHJEMMEL`, suggested | Not emitted. Would carry `method`, `confidence`, `evidence`, `review_status` (issue #8). | None |
| `DELER_LOVHJEMMEL`, `link_class: context` | **Emitted by PR #38. Name confirmed by the owner on 2026-12-19.** A service and a regulation name the same law. | `ogl_ontology.links.chain` |
| `GJELDER_GRUPPE`, `link_class: curated` | **Emitted for issue #41.** A user group is the user base of a service area. Curated by the Claude track, not reviewed. | `ogl_ontology.groups` |
| `FINANSIERES_AV`, `link_class: curated` | **Emitted for issues #10 and #12.** A service area or a benefit is financed by state budget lines. Curated by the Claude track, not reviewed. | `ogl_ontology.budget` |
| `OVERFOERES_TIL`, `link_class: curated` | **Emitted for issues #10 and #12.** Budget lines are transferred to a level of government (`level:kommune`, `level:fylkeskommune`). Used for the general grant only. | `ogl_ontology.budget` |
| `MAALES_AV`, `I_REGION`, `TILHOERER_NIVAA` | Proposed. Not emitted. | None |

**`HAR_LOVHJEMMEL`, asserted.** One record per `service_legal_link`, in input order. No input link is edited or dropped.

**`asserted` means stated by a named source.** Approved by the owner on 19 December 2026. Until then the only source of stated service-to-law links was the catalogue. A link is `asserted` when a source that publishes the service or form states the legal basis itself, and `provenance.source` names that source. Reading a section number out of the source's own free-text reference is still the source's statement; the text as written is kept on the link (`reference_as_written`). A link made from a name, a purpose or any other text that does not state a legal basis is never `asserted`.

**Forms in Oppgaveregisteret (issue #87).** What `python -m oppgaveregisteret forms` emits.

- **`reporting_form`**: `id` (`service:brreg:{guid}`, the id the catalogue's eight Brønnøysund forms already have), `identifier`, `uri`, `title`, `form_number`, `status_as_written`, `approved_as_written`, `owner` (`id`, `id_scheme`, `name`), `purpose`, `purpose_categories`, `reporting_forms`, `target_group` (`units_stated`, `industry_codes`, `organisation_forms`, `only_with_employees`), `web_addresses`, `legal_link_count`, `provenance`.
- **`service_legal_link`**, with the fields the resolver reads (`id`, `service_id`, `service_uri`, `target_url`, `predicate`, `pattern`, `provenance`) and what the source wrote: `target_kind_as_stated` (`law`, `regulation`), `title_as_written`, `date_code_as_written`, `reference_as_written`, `under_law_date_code` (for a regulation), `target_url_built_by`, `sections_read_from_reference`, `spans_as_written`, `reference_without_a_section_sign`, `reference_may_be_a_span`.
- **For this source `target_url` is built by the connector, and the link says so** (`target_url_built_by: connector`). Elsewhere in this contract `target_url` is the URL the source states, unchanged; the register states a date code and a reference, not a URL. The address is built in the short form the register itself writes when it gives one, `https://lovdata.no/lov/{date}-{number}` or `https://lovdata.no/forskrift/{date}-{number}`, with `/§{section}` for each section number read after a `§` sign in the reference. Nothing is added that the source did not give: no folder of Lovdata's site, and no section the reference does not state. An address the source wrote out is used unchanged, one link per address (`pattern: address_in_reference`, `target_url_built_by: null`). A date code that cannot be read gives `target_url: null`.
- **A span of sections is kept as written and not expanded** (`spans_as_written`, `reference_may_be_a_span`). The link points to the law. A section of another document named later in the reference is not read.
- **A number without a `§` sign before it is not a section.** The link then points to the law.
- **Scope.** Reporting duties of businesses to the state. These records are not the services people receive and must not be presented as such. Their ids start with `service:`; a count of services must leave them out or name them.
- **A form that is also in the catalogue has links from both sources.** Both are kept; the ids differ.
- **Hard checks:** the count equals what the source states, every form has an id, a name and an owner, and no id is used twice.

| Field | Value |
| --- | --- |
| `id` | `link:` plus 20 hex characters (section 2) |
| `type`, `link_class`, `method` | `HAR_LOVHJEMMEL`, `asserted`, `source_asserted` |
| `confidence`, `review_status` | null. An asserted link has no score |
| `from`, `service_uri` | the service record id and the URI the catalogue published |
| `to` | the law-graph node the link points at: a section id, a `law:` id, a `forskrift:` id, or null |
| `to_document` | the `law:` or `forskrift:` id of the document, or null |
| `target_url` | the URL the source states, unchanged |
| `target_eli`, `target_eli_source` | the ELI, and `pack` or `rule` (section 2) |
| `target_granularity` | `section`, `law`, `forskrift`, or null |
| `target_status` | `current` (in the laws pack, or for a regulation in the pack of central regulations), `not_in_current_pack`, `unverified` (a regulation, when the run was not given the regulations pack), or `unresolved` (not a Lovdata document). Never `repealed`. A regulation that is not in the pack of central regulations may be local, or may never have been in that pack; nothing here says it is not in force |
| `target_collection` | for a regulation found in the pack, the folder Lovdata files it under: `sf` (central regulations), `del` (delegations), `ins` (instructions), `stv` (Storting resolutions). Null otherwise |
| `section_group` | set with the note `number_names_a_group_of_sections`: a list of `anchor` and `chapter`. Null otherwise. The chapter id is looked up in the law graph and is null where the graph has no node for the heading; it is never built from the anchor |
| `regulation_with_the_same_number` | set when the source's code says law, no current law has the number, and a regulation in the pack has it: `id`, `collection`, `title`. Adds `code_says_law_and_a_regulation_has_this_number` to `resolution_notes`. **The link is not corrected**: `to` and `to_document` still hold the law id the source's code gives, and nothing says which of the two the source meant |
| `section_number`, `section_raw` | the section number in the law graph's compact form, and the text after `§` as written |
| `resolution_notes` | why a link stopped short: `bare_section_sign_in_source`, `section_not_found_in_law_graph`, `section_number_ambiguous_in_law_graph`, `law_not_in_current_pack`, `section_not_looked_up_number_may_be_a_span` (the source wrote the number alone after a double section sign, as in "§§ 15-19": a section or a span, so it is not looked up), `number_names_a_group_of_sections` (the number is a heading over several sections, such as "§ 7-6" over §§ 7-6-1 to 7-6-7; the link stays on the document and `section_group` names each such heading by the pack's `anchor` and, where the law graph has a node for it, its `chapter` id), and for regulations `regulation_not_in_central_pack`, `section_not_found_in_regulation`, `section_number_ambiguous_in_regulation`, `title_as_written_names_another_regulation`, and others |
| `source_link_id`, `source_pattern`, `source_predicate`, `provenance` | copied from the `service_legal_link` |
| `reference_as_written`, `reference_may_be_a_span` | copied from the `service_legal_link` when the source has them (Oppgaveregisteret, issue #87); null otherwise. A link whose reference may be a span of sections must not be presented as covering one section only |
| `title_as_written`, `title_of_target`, `title_as_written_names_another_document` | the title the source wrote beside its code, the title of the law the code names (from the laws pack), and whether the two share no word (words of four letters or more, compared on their first seven letters, common words left out). True adds `title_as_written_names_another_law` to `resolution_notes`. **The mark decides nothing and the target is not corrected:** the link follows the code the source states, and the source may have written the wrong code or the wrong title. A misspelt title, or an address written where the title should be, is marked too. Null when the source gives no title, the law is not in the pack, or the target is a regulation (regulation titles are not looked up) |

A section id in `to` is looked up in the law graph by law and section number. It is never built from the number.

**`altinn_resource` (issue #7).** What `altinn_resources` emits: one record per resource in Altinn's resource registry.

- **A resource is what access in Altinn is given to**: an app or form, a message box, a data interface, a consent. Most are not services people receive. The id is therefore `altinn:resource:{identifier}` and not `service:…`, and a count of services must not take these in without saying so.
- **Fields.** `id`, `type`, `identifier`, `uri_in_felles_datakatalog` (`https://platform.altinn.no/resourceRegistry/{identifier}`, the address the catalogue uses for the same resource), `title`, `description`, `resource_type`, `status_as_written`, `owner` (`id`, `id_scheme`, `orgcode`, `name`), `level`, `level_basis`, `level_read_from_unit`, `owner_organisation_form`, `owner_sector_code`, `owner_sector_name`, `owner_name_says_test`, `available_for`, `delegable`, `visible`, `homepage`, `keywords`, `references`, `created_at`, `updated_at`, `provenance`.
- **`level`** is read from Enhetsregisteret for the owner's organisation number, never from a name. In this order: the owner's own organisation form (`KOMM` kommune, `FYLK` fylkeskommune, `IKS` interkommunalt, `STAT` stat) or administration sector (6100 `stat`; 6500 `kommunal_sektor`, the local sector without a form that tells kommune from fylkeskommune); then the same for the units above it, nearest first (`level_basis` `unit_above:…`, with `level_read_from_unit`); then a sector that says who owns an undertaking (1110, 1120, 3100 and 3900 give `statlig_eid_virksomhet`; 1510 and 1520 `kommunalt_eid_virksomhet`). **When none of these says, `level` is null** (`form_and_sector_do_not_say`): a private company or an association is not placed. It is also null when the owner has no organisation number or Enhetsregisteret does not have it. `owner_sector_name` holds Enhetsregisteret's own name for the sector.
- **`owner_name_says_test`** is true when the owner's name has a word that starts with "test" ("Testdepartementet", "Basefarm TEST"). It is the one thing read from a name. A test owner's resources are kept and marked.
- **No legal link is read.** The registry states none.
- **Hard checks:** every resource has an identifier, and no id is used twice.
- **On 19 December 2026:** 2,258 resources from 85 owners with an organisation number (the registry's short codes number 119, because some owners are written with two codes), and one test owner without a number. By level: stat 2,031 (23 of them read from a unit above: Husbanken and Lånekassen under their ministries), kommune 138 (4 kommuner), interkommunalt 9, statlig eid virksomhet 31 (Norges Bank, Norsk helsenett, Elhub), kommunalt eid virksomhet 1, none 48. Of the 48: 18 from eight owners the rule cannot place (private companies and associations, and Oslo kommune's unit 971183675 and Statens pensjonskasse, whose records in Enhetsregisteret have neither a sector nor a unit above); 25 from two owners Enhetsregisteret does not have; 5 from the owner without a number. 58 resources have an owner whose name says test. 148 resources belong to local government. Against the catalogue fetched earlier the same week: 1,578 resources are in both, 24 are in the catalogue only, and 680 are in the registry only (380 apps, 285 Maskinporten interfaces, 9 system resources, 4 access resources, 2 broker services).
- **Licence:** none found for the registry's content. Claimed: nothing. Not verified.

**`DELER_LOVHJEMMEL`.** The name was the Claude track's proposal in PR #38. It is not in the proposal's Vedlegg A or in the draft contract. The owner confirmed it on 2026-12-19.

- **Meaning.** A service rests on a law or section (an asserted `HAR_LOVHJEMMEL` link), and a regulation is issued under a law or section (a `basedOn` edge). When both name the same law, one record is written per service link and regulation.
- **It is context, never a legal basis.** A record says the service and the regulation share a legal basis. It does not say the regulation governs the service. It is never written as `HAR_LOVHJEMMEL`, asserted or suggested, and it is kept in its own file.
- **`match`.** `section` when the regulation is based on the very section the service link names; `law` when it is the same law, another section or none. Most records are `law` matches, and a large law has many regulations that have nothing to do with a given service.
- **Join key.** The law id and section number each source wrote, read with `ogl_ontology.ids` from the service link's `target_url` and the edge's `href`. Nothing is matched on titles or text. Regulation-to-regulation `basedOn` edges are not followed.
- **Id.** `link:` plus 20 hex characters (section 2). It shares the `link:` prefix with service legal links and asserted links; read `type` to tell them apart.
- **Fields.** `id`, `type`, `link_class` (`context`), `method` (`shared_legal_basis`), `confidence` and `review_status` (null), `match`, `service_id`, `service_uri`, `service_link_id`, `service_target`, `service_target_status`, `law`, `lov_id`, `section_number`, `regulation_id`, `regulation_eli`, `regulation_title`, `regulation_in_pack`, `based_on_edges`.

**`GJELDER_GRUPPE`.** The name is from the draft contract. The record form is the Claude track's proposal for issue #41. The owner accepted `curated` as a link class on 2026-12-19; the id forms stay provisional.

- **Meaning.** The residents in an age band are the user base of a service area. Seven service areas and eight links are curated so far.
- **`link_class: curated` is a fourth class, next to `asserted`, `suggested` and `context`.** The link is not stated by a source, so it is not `asserted`. It is not produced by a scoring method, so it is not `suggested` and `confidence` is null. A person wrote it down and pointed at the rule. `review_status` is `unreviewed` until the owner or a domain reviewer accepts it. It is never presented as a fact from a source.
- **`basis`.** `age_in_law`: a law or regulation states the age. `age_from_grade`: the law states school grades and the ages are the normal ages for those grades. `not_age_limited`: the law sets no age and the group is a planning choice (health and care services, 67+ and 80+).
- **`legal_basis` and `age_rule_source`.** The section that sets up the service, and the section that states the age (null when `basis` is `not_age_limited`). Each has `ref` as written, `document`, `eli`, `section_number`, `section` and `status`. A law section is looked up in the law graph, never built. A regulation gets `status: regulation_not_checked_against_pack`; a test checks it against the pinned regulations pack.
- **Fields.** `id`, `type`, `link_class` (`curated`), `method` (`curated_age_rule`, or `curated_planning_group` when `basis` is `not_age_limited`), `confidence` (null), `review_status` (`unreviewed`), `from` (service area id), `service_area_label`, `level` (`kommune` or `fylkeskommune`), `to` (group id), `basis`, `legal_basis`, `age_rule_source`, `evidence`.
- **Not linked to catalogue services.** None of the 1,610 services in Felles datakatalog states an audience, and none has an asserted legal link to the five laws the service areas rest on. The service area stands in for municipal services until issues #7 and #9 bring them in.

**`population_by_age`.** What `ssb_pxweb` emits: SSB's figures, unchanged. One record per kommune and series. Fields: `id`, `type`, `table`, `table_updated`, `contents_code`, `series` (`registered` or `projected`), `alternative` and `alternative_label` (null for registered; `MMMM`, `LLML`, `HHMH` by default), `region_klass`, `region_code`, `region_name`, `region_valid_from`, `age_codes`, `years` (year to a list of persons, one per age code), `provenance`. Age is age on 1 January. Klass starts a new period when a kommune changes name, so `region_valid_from` is the start of the current name.

**Regions over time (issue #5).** What `python -m ssb_pxweb regions` emits, from SSB Klass classifications 131 (kommune), 104 (fylke), 127 (fylkeskommune) and 103 (bydel), over the whole history Klass has.

- **`region_period`** (`regions.jsonl`): one record per period in which Klass gives a region one code and one name. `id` `region:{klass}:{code}@{valid_from}`, `type`, `klass`, `level`, `code`, `name`, `valid_from`, `valid_to` (the first day the code and name no longer hold; null while the period is open), `valid_from_is_first_day_in_klass` (true when the period starts on 1838-01-01, the first day Klass has, so the real start may be earlier), `unspecified` (true for Klass's code "Uoppgitt", which is not a place), `provenance`. A name change starts a new period with the same code.
- **`region_change`** (`region_changes.jsonl`): one record per row of Klass's own list of changes. `id` `region_change:{klass}:{old code}>{new code}@{date}`, `type`, `klass`, `level`, `change_date`, `kind` (`code` or `name`), `old_code`, `old_name`, `new_code`, `new_name`, `old_region` (the period the old code had the day before), `new_region` (the period the new code has on the day), `provenance`. A merger is several rows with one new code; a split is several rows with one old code. Nothing is worked out from names, and no share of population or area is given.
- **Hard checks:** the regions valid on 1 June 2019, 2020, 2024 and 2026 are exactly those Klass's `codesAt` gives for the day; no id is used twice; every kommune, fylke and fylkeskommune code that was valid on the first of those days and not on the last has a row of change. For bydeler that last check is a stated fact and not a failure: Klass has no row of change for the Bergen bydeler when the kommune went from 1201 to 4601.
- **What Klass does not have.** There is no table of changes between the fylkeskommune versions of 1972 and 2003, so the changes for fylkeskommuner start in 2003; the manifest says so in `changes_cover_from`. The later start is used only when Klass answers 404; any other failure stops the run. For kommuner and fylker a list that does not start on the first day fails the run.
- **Against KOSTRA.** The manifest lists the four-digit region codes of KOSTRA table 12367 that are not a kommune code in Klass.
- **On 19 December 2026:** 1,702 periods (kommune 1,486 over 1,199 codes, fylke 62, fylkeskommune 66, bydel 88) and 2,226 changes (kommune 2,099, fylke 54, fylkeskommune 31, bydel 42). Kommuner on the four days: 422, 356, 357, 357, without "Uoppgitt". Of 839 four-digit region codes in table 12367, 838 are a kommune code in Klass; 2111 is not. Two bydel changes have no period before.
- **Licence:** SSB's CC BY 4.0, claimed, not verified.

**SSB's table catalogue (issue #15).** What `python -m ssb_pxweb tables` emits.

- **`ssb_table`** (`tables.jsonl`): one record per table SSB lists in Statistikkbanken. `id` `ssb:table:{number}`, `type`, `table`, `label`, `updated`, `first_period`, `last_period`, `time_unit`, `category`, `subject_code`, `variable_names`, `paths` (the subject paths SSB files the table under, each step with `id` and `label`), `link`, `provenance`.
- **`ssb_table_variable`** (`variables.jsonl`): one record per variable of the tables named with `--variables`. `id` `ssb:table:{number}:{variable}`, `type`, `table`, `table_label`, `table_updated`, `variable`, `position`, `label`, `role`, `values`, `value_codes`, `value_labels`, `provenance`. Value codes are read only for the tables named; the metadata of every table would be thousands of requests.
- **Hard checks:** the number of tables equals the number SSB states in the same answer; no id is used twice; every table named with `--variables` is in the list.
- **On 19 December 2026:** 3,795 tables, the number SSB states, under 23 top subjects. Table 14746 has 373 regions, 106 ages, 9 alternatives and 25 years.
- **Nothing is linked.** A table is not tied to a law, a service or a KOSTRA function here.
- **Licence:** SSB's CC BY 4.0, claimed, not verified.

**`kommune_user_groups`.** One record per kommune, built by `ogl_ontology.groups` from the records above and the links. Fields: `id`, `type`, `region_id`, `region_code`, `region_name`, `registered_year`, `registered_total`, `counts_are` (`residents_in_age_band`), `sources`, and `groups`: `group_id`, `label`, `partition`, `registered`, `projected` (alternative to year to persons, for 2030, 2040 and 2050), `change_pct` (main alternative against registered; a large percentage on a small count, such as 3 residents, says little), `service_areas`. A count is the number of residents in the age band. It is not the number of people who use the service.

**`table_observation`.** What `ssb_pxweb service-users` emits: one cell of a KOSTRA table for one kommune, unchanged. Fields: `id`, `type`, `table`, `table_updated`, `contents_code`, `contents_label`, `dimensions` (variable to value code), `dimension_labels`, `region_klass`, `region_code`, `region_name`, `region_valid_from`, `years` (the latest year to the figure, or null), `status` (year to SSB's mark when there is no figure: `.`, `..` or `:`), `provenance`.

**Measures on a kommune profile (issue #43).** Each entry in a group's `service_areas` gets `measures`, one per curated measure for that service area and group: `measure_id`, `label`, `table`, `contents_code`, `cells` (the cells added together), `year`, `users`, `marks`, `residents_year`, `per_100_residents`, `more_users_than_residents`, `estimate`.

- **`users` is SSB's count.** It is null when SSB gives no figure for any cell the measure needs; `marks` then holds SSB's marks, and no rate or estimate is computed.
- **`per_100_residents`** is users divided by the registered residents in the group. Users are from `year` (2025) and residents from 1 January of `residents_year` (2026). It can pass 100: 69 kommuner have more pupils than residents aged 6–15, and 13 have more children in barnehage than residents aged 1–5. SSB counts children and pupils in the kommune where the barnehage or school is, and residents where they live, and the two are counted on different dates. `more_users_than_residents` is true when the rate is above 100 (issue #62).
- **The estimate carries a rate above 100 forward.** It is today's rate times projected residents, so a kommune that takes in pupils from its neighbours is estimated to keep doing so.
- **`estimate` is not an SSB figure.** `method: constant_rate`, `is_ssb_figure: false`: today's rate times the projected residents in the main alternative. It assumes the share who use the service stays as it is.
- **Measures are never added together.** The three care service groups overlap.
- **The groups are not the only users.** In 2025, 100,332 of 213,658 users of home services were under 67. The measures count users in the group's age band only.

**`state_budget_line` (issue #10, first part).** What `dfo_statsregnskap` emits: one record per year and post, in kroner. Fields: `id`, `type`, `year`, `kapittel`, `kapittel_name`, `post`, `post_name`, `side` (`expenditure` for chapters below 3000, otherwise `income`), `post_type` (DFØ's name), `post_group`, `programomraade`, `programkategori`, `fagdepartement`, `adopted` and `adopted_rows`, `changes` and `change_rows`, `appropriation` (adopted plus changes), `carried_in`, `carried_out`, `decisions` (date, kind, DFØ's label, amount), `provenance`.

- **`post_group` is read off the post number**, by the state budget's own ranges: `operations` 01–29, `investment` 30–49, `transfers_within_state` 50–59, `transfers_to_kommuner` 60–69, `transfers_to_others` 70–89 (which also holds grants to state-owned bodies), `loans_and_capital` 90–99. DFØ gives 50–59 and 70–89 the same name; they are kept apart here because the first stays inside the state. The run fails when DFØ's `Post_type` disagrees with the post number.
- **Several adopted rows for one post are summed** and counted in `adopted_rows`.
- **Licence not established.** The manifest records `claimed: null`, `verified: false`.

**Budget changes and the Stortinget case behind each (issue #11).** What `core/ontology/lab/run_budget_decisions.py` emits from `ogl_ontology.budget.decisions`: `budget_decisions_linked.jsonl`, one `budget_decision` record per change row of DFØ's file, and a report.

- **The join is on kind of document, number and session, and nothing else.** DFØ's text `Prp: p146/24-25 i540/24-25` names Prop. 146 and Innst. 540 of 2024-2025. Stortinget's case list gives each case a reference that names the same documents. No title, date or amount is compared.
- **Fields.** `id` (the budget line id, `#`, and 12 hex characters), `type`, `budget_line`, `year`, `date`, `amount`, `label_as_written`, `reads_as` (`documents`, `wage_settlement`, `other_text`), `documents` (`kind` `proposition`, `recommendation` or `decision`; `number`, `letters_as_written`, `session`, `as_written`), `status`, `cases`, `notes`, `links`.
- **`status`.** `one_case`; `several_cases` (the document is in more than one case, and the row is linked to all of them: the budget proposition is in one case per committee recommendation); `documents_in_different_cases` (the proposition and the recommendation the row names are in different cases; linked to neither); `no_case_in_the_sessions_read`; `session_not_read`; `names_no_document`.
- **A link** (`links`, one per case): `type` `VEDTATT_I_SAK`, hashed `id`, `link_class` `asserted`, `method` `source_asserted`, `asserted_by` `["dfo", "stortinget"]`, `from` the budget line, `to` `storting:case:{id}`, `case_reference_as_written`, `row_status`, `cases_the_row_is_linked_to`, `confidence` and `review_status` null. **A row whose document is in several cases gives one link per case, and each such link says `row_status: several_cases` and how many cases the row is linked to.** It is one decision on the post, not one per case; a count of decisions must count rows, not links. DFØ states the document and Stortinget states which case the document is in; nothing is inferred. **The name `VEDTATT_I_SAK` is the Claude track's proposal** and awaits the owner.
- **Not linked.** The adopted budget ("Saldert budsjett") names no document in DFØ's file. Rows about wage settlements and rows with other text name none. A row that names only a decision number (`v332/21-22`) is not linked.
- **Measured on 19 December 2026** (DFØ's file for 2014 to 2026; cases of the sessions 2013-2014 to 2026-2027, 8,780 cases): 18,900 change rows; 16,786 name a proposition or a recommendation; 16,685 of them are linked to a case (0.994), 15,809 to one case and 876 to several; 101 name two documents that are in different cases; 2,114 name no document (2,024 wage settlements, 35 other text, 55 only a decision number). Every year is at 1.00 except 2018 (one row) and 2023 (0.95). The 2023 rows are two texts: `p15/23-24 i138/23-24`, where Stortinget has Prop. 15 S with Innst. 127 S and 139 S, and Innst. 138 S on two other cases; and `p23/23-24 i126/23-24`, where Prop. 23 S has Innst. 145 S. They are marked and not corrected.

**`state_transfers` (issue #14, first part).** What `core/ontology/lab/run_state_transfers.py` emits from `ogl_ontology.budget.transfers`: one record per year with every post 60 to 69 of the state budget.

- **`class`** is read off the side of the budget: `transfer_out` for an expenditure post, `payment_in` for an income post (chapters from 3000). No post falls outside the two.
- **`level_as_named`** is `kommune`, `fylkeskommune`, `kommune og fylkeskommune` or `not_named`, read from the words of the chapter's and the post's own names and nothing else (`level_basis: words_in_the_names`). "Barnehager" names no level, and gets none.
- **`curated_links`** are the hand-written links of `state_budget_links.csv` that cover the post.
- **Fields per post:** `budget_line`, `kapittel`, `kapittel_name`, `post`, `post_name`, `department`, `class`, `adopted`, `appropriation`, `level_as_named`, `level_basis`, `curated_links`. The record also has `summary` and `what_is_not_here`.
- **What a post pays for, as a service or a KOSTRA function, is not worked out.** The issue's `OVERFOERES_TIL` mapping to KOSTRA functions is not built; this is the list it would start from.
- **On DFØ's file fetched 19 December 2026.** 2025: 103 posts, 100 transfers out (351.4 billion kroner adopted) and 3 payments in (2.7 billion). 2026: 101 posts, 98 out (363.3 billion) and 3 in (3.1 billion). For 2026 the names say kommune for 28 posts (59 % of the money), fylkeskommune for 5 (16 %), both for 4 (10 %) and neither for 61 (15 %). 13 posts with 73 % of the money have a curated link, nearly all of it the general grant; 85 posts, 96.8 billion kroner, have none. The largest without one are the compensation for value added tax (33.6 billion), the integration grant (17.4 billion) and the grant for resource-demanding services (14.2 billion).

**`state_budget_view` and the budget links (issues #10 and #12, first part).** One record per year from `ogl_ontology.budget`: `split` (adopted expenditure by post group, with `operations_and_investment`, `transfers_to_kommuner_and_others`, `moved_inside_the_state_or_lent`), `links`, `general_grant_seen_twice`, `not_covered`.

- **The split says how money is appropriated, not who produces the service.** Posts 70–89 are not only money that leaves the state: they also hold grants to bodies the state owns, such as the regional health enterprises (chapter 0732, about 237 billion kr in 2026, 8 % of adopted expenditure). The post number says how the money is appropriated, not who produces the service. `operations_and_investment` is therefore not all the state produces, and `transfers_to_kommuner_and_others` is not all paid out of the state; the record carries `transfers_to_others_includes_state_owned_bodies: true`.
- **A link's amount is gross and is not added to the kommune cost of the same service.** State child welfare (chapter 0855, 9,932 million kr in 2026) is partly paid by kommuner (income chapter 3855, post 60, 3,081 million), and that payment is inside the barnevern cost line of `kommune_service_costs`.
- **Links are curated** (`link_class: curated`, `method: curated_budget_line`, `review_status: unreviewed`), from `state_budget_links.csv`. `kind` is `general_grant` (type `OVERFOERES_TIL`, to `level:kommune` or `level:fylkeskommune`, never to a service), `earmarked_grant` or `state_operations` (type `FINANSIERES_AV`, from a service area), or `household_benefit` (type `FINANSIERES_AV`, from `benefit:{slug}`).
- **A link names a chapter and either posts or a post group**, so a chapter's operating posts and its transfers can be linked apart. `posts` lists the lines found for the year with `adopted` and `appropriation`; `posts_not_in_budget` lists named posts the year does not have, and `adopted` is then null when none is found.
- **`group_id` and `basis`.** A benefit has a user group only when a law states the age (`age_in_law`) or the group is a stated approximation (`approximate`). `no_matching_group` means the project has no group that fits. `per_resident_in_group` is the adopted amount divided by all residents in the group, with `is_what_a_recipient_gets: false`.
- **`general_grant_seen_twice`** puts the state budget's general grant to kommuner next to the general grant in the kommune accounts. It is the same money seen from both sides, possibly for different years, and the two are never added. The same holds for every transfer to kommuner.
- **Ids.** `link:` plus 20 hex characters of sha256(`state_budget`, newline, the row id). `benefit:{slug}` and `level:{name}` are provisional forms.
- **Not covered.** Tax deductions, the state accounts, and every budget line without a curated link (about three quarters of adopted expenditure).

**`kommune_service_costs` (issue #13, first part).** One record per kommune, built by `ogl_ontology.groups.costs` from the accounts records. Amounts are in 1000 kroner, as SSB publishes them; per resident and per user are in kroner. These are accounts for one year (`year`), not budgets.

- **`lines`.** One per cost line: one or more KOSTRA functions that belong to a service area. No function is in two lines. Fields: `id`, `service_area`, `label`, `functions`, `functions_without_figure`, `gross`, `own_production`, `purchased_production`, `transfers`, `transfers_to_others`, `user_fees`, `operating_income`, `net`, `not_in_the_split`, `transfers_share_of_gross_pct`, `purchased_share_of_gross_pct`, `net_share_of_kommune_net_pct`, `per_resident`, `per_user`.
- **Production and transfers are SSB's own aggregates.** `own_production` is corrected gross operating expenditure, `purchased_production` is purchases that replace the kommune's own production, `transfers` is transfers paid. They are not built from single account codes here. `not_in_the_split` is gross minus the three; it is kept, not explained.
- **`per_resident`** is net divided by the registered residents in the line's group. It is given where the `GJELDER_GRUPPE` link rests on an age rule: an age stated in a law or regulation, or the normal ages for school grades. The three care lines have none, because the law sets no age and the cost covers users of all ages.
- **`per_user`** is net and gross divided by SSB's user count for the line, with the table and year. The user count must be the users the kommune pays for: grunnskole uses pupils in municipal schools only, because private schools are financed by the state. Barnehage divides the cost for all children by children aged 1–5, the only count fetched; children under 1 and aged 6 are in the cost and not in the count, so the figure is slightly too high. The care lines use users of all ages. It is null where no user count exists, and its amounts are null where SSB gives no figure.
- **`financing`.** `free_income`, `general_grant`, `tax`, `other_state_transfers`, `property_tax`, `gross_operating_income`, `gross_operating_expenditure`, `net_operating_expenditure`, for the kommune as a whole.
- **Free income is not earmarked** (`free_income_is_not_earmarked: true`). No part of the general grant or tax is attributed to a service. `net_share_of_kommune_net_pct` says how much of the kommune's net operating expenditure a line takes, and nothing about which income paid for it.
- **Not covered.** Benefits the state pays to households, tax deductions, the state budget, and investment.

**The combined law graph (issues #58 and #59).** `benchmarks/build_corpus_graph.py` reads every file in the two packs and writes one graph. Its `meta` says what became of the files.

- **`files`** is the number of files read per pack, and **`documents`** the number of law and regulation nodes. Files equal documents plus the two kinds of files left out below. A pack test holds this.
- **A law without sections is left out and listed.** The parser builds a law from its sections and refuses one that has none. `files_left_out` lists each such file with the pack and the parser's reason, and `files_left_out_count` counts them: four old laws in the pinned pack. A file is left out only when the parser says it cannot read it; any other error stops the build. The rule is the same for both packs.
- **A regulation without sections is a document with no children.** Many are resolutions with a heading only. `documents_without_sections` counts them: 1,294 of 5,276 in the pinned pack.
- **One file per document id.** The laws pack has the Constitution twice under `law:1814-05-17-0`, in bokmål and in nynorsk. The build keeps one file and leaves the other out whole, so a document is never a mix of two files. It keeps the bokmål file (`<html lang="nb">`) when there is one, else the first by file name. `same_document_id` lists the id with the file kept and the files left out, and `files_left_out_for_same_document_id` counts them. Both language versions of the Constitution are equally valid law; the graph holds the bokmål text and structure only.
- **`pack_dates`** (issue #63) says when Lovdata last changed each pack: the time of the newest file in it, read from the pack itself by `law_graph_agent.packs.pack_date`. Lovdata rebuilds the packs every night under the same file name, so the checksum says which pack was read and this date says how old the law data is. The regulations export's manifest carries the same two dates as `laws_pack_date` and `regulations_pack_date`, `site/data/impact.json` carries them under `inputs`, and the page shows them. The pinned packs are from 16 December 2026 (laws) and 18 December 2026 (regulations). The pin is renewed by hand in a pull request, not on a schedule.
- **Counts after this change:** 620,837 nodes and 668,180 edges, against 620,839 and 668,193 before. The benchmark results of 19 December 2026 were measured on the earlier build.

**Law graph questions (issue #51).** `ogl_ontology.lawgraph` reads a law-graph file and answers from its `HENVISER_TIL` and `HJEMLER` edges. It adds no link and writes a file only when asked. Three records:

- **What kind of document (issue #60).** The two packs hold more than laws and regulations, and a count must say what it counts. `ogl_ontology.lawgraph` puts two fields on every document it reads from a graph:
  - **`collection`** is the folder Lovdata files the document under, read from its `dokid`: `nl` (laws), `sf` (regulations), `del` (delegations of authority), `ins` (instructions) and `stv` (Storting resolutions, mostly on taxes and duties). The pinned regulations pack has 3,572 `sf`, 1,435 `del`, 186 `ins` and 83 `stv`.
  - **`act_kind`** is `amendment_act`, `repeal_act` or `entry_into_force_act` for a law that only changes, repeals or puts into force other laws, else null. Lovdata gives no flag for this. It is read from how the title starts ("Lov om endring(er) i …", "Lov om oppheving/opphevelse av …", "Lov om ikrafttredelse/ikraftsetting …") and the record says so (`act_kind_basis: title`). An act titled another way is counted as a law in its own right. Of the 749 laws in the graph, 643 are laws in their own right, 98 amendment acts, 6 repeal acts and 2 acts on entry into force. Amendment acts stay in the pack until their changes are merged.
  - These are not fields of the law-graph schema. They are readings in this layer; the node keeps `dokid` and `title` as the source gave them.
  - **`document_kinds`** returns the counts above for a graph.
- **`referring_to`** (value example 1). `query` (`input`, `document`, `title`, `section_number`, `section`, `section_title`, `scope`, `status`), `referring` (one entry per other document: `id`, `type`, `title`, `eli`, `relations`, `edges`, `sections`), `totals`, `not_in_the_graph`. For a section, only documents that refer to that section are listed; documents that refer to the law as a whole only are counted. For a whole law, every document that refers to the law or to any section of it is listed, and `of_which_refer_to_the_law_node` says how many name the law itself. References from inside the same document are counted apart. `relations` are `HENVISER_TIL`, `ISSUED_UNDER` (a `HJEMLER` edge from the regulation's own header, evidence `metadata basedOn`) and `HJEMMEL_IN_TEXT` (a `HJEMLER` edge from running text that says "hjemmel i"). Only the first counts in `issued_under_it`; the second is counted in `say_hjemmel_in_text_only`. `status` is `ok`, `not_a_legal_reference`, `document_not_in_graph`, `section_not_found_in_graph` or `section_number_ambiguous_in_graph`.
- **`most_referenced`** (value example 4, first step). `level` (`section` or `document`), `rows` with `referring_documents`: the number of distinct other documents that refer to the target or are issued under it. Each row also has `of_which_amending_acts` and `referring_documents_without_amending_acts`, and the rows are ordered by the last one (`ordered_by` says so): an amendment act names the laws it changes and leaves the pack when the change is merged, so it should not lift a law in the list. In `referring_to`, `totals` gives `referring_laws_in_their_own_right`, `referring_acts_that_amend_repeal_or_put_into_force` and `referring_by_collection` next to the older counts, and every referring document carries `collection` and `act_kind`. `referring_regulations` still counts every document from the regulations pack. The record says what it is not: a finding that a provision is unclear, outdated or in conflict.
- **`eu_acts_cited`** (value example 3, first step). One row per EU act, keyed by the CELEX number Lovdata's link carries (`eu/32016r0679` gives `32016R0679`): `celex`, `kind` (`directive`, `regulation`, `decision`, `other`), `eur_lex`, `citations` as written, `cited_in` (documents and sections). A citation is not a statement that the provision implements the act. The link may end in `*` or name a part of the act (`eu/32019r0006/a119`); both are read as the act. `eu_links_read` and `eu_links_not_read` say how many links with an `eu/` address were read and how many were not (treaties and forms not known here), with examples. An act referred to by name only, without a link, is not counted.
- **What these can never return:** circulars, court decisions, preparatory works, regulations that are not central, and earlier versions of a law. None of them is in the graph.

**Storting cases and decisions (issue #53).** What `stortinget` emits, one record per case and per decision of a session, in id order.

- **Sessions before 2025-2026 (issue #102).** The connector was written against the two newest sessions. Two values the twelve sessions from 2013-2014 to 2024-2025 hold are now named: case status 6, `bortfalt` (the name the XML answer gives the same case), and decision kind `RO`, which Stortinget names "Henstillinger" (`henstilling`; the Norwegian word is kept, it is not a request to the government). A value without a name still fails the run, and the manifest lists it under `unknown_case_codes` or `unknown_decision_kinds`. With the two named, all fourteen sessions run with these checks passed (19 December 2026).
- **`storting_case`.** `id`, `type`, `source_id`, `session`, `handled_in_session`, `title`, `short_title`, `case_type` (`budsjett`, `alminneligsak`, `lovsak`) and `case_type_code`, `status` (`behandlet`, `til_behandling`, `mottatt`, `trukket`, `bortfalt`) and `status_code`, `document_group` and `document_group_code`, `reference` (the documents as Stortinget writes them, such as `Prop. 42 L (2026-2027)`), `committee`, `topics`, `proposers` (representative id and party), `last_updated`, `provenance`.
- **`storting_decision`.** `id`, `type`, `source_id`, `session`, `number`, `case_id`, `kind` (`request_to_government`, `budget`, `general`, `constitution`, `henstilling`) with Stortinget's `kind_code` and `kind_name`, `title`, `decided`, `text`, `appropriations`, `tables_not_read`, `post_rows_without_amount`, `follow_up`, `provenance`. A kind code other than the five seen so far (`ANMOD`, `BUDSJETT`, `ANNET`, `GRUNNLOV`, `RO`) gives `kind: other` and fails the run.
- **The code names are Stortinget's own.** The JSON answer gives case type, status and document group as numbers. The names are the ones the XML answer gives for the same cases, compared for session 2026-2027 on 2026-12-19. A number the code lists do not know is kept, its name is null, and the run fails.
- **`text` is the decision without markup**, one line per paragraph or table row.
- **`appropriations`** is filled for budget decisions only: `kapittel`, `kapittel_name`, `post`, `post_name`, `amount` in kroner. A table is read only when its heading has `Kap.`, `Post` and `Kroner` and the text before it says "bevilges under". The amount is the first `Kroner` column. Income is a positive amount, as Stortinget writes it. Every other table is counted in `tables_not_read` and not read. A post row without an amount in that column is left out and counted in `post_rows_without_amount`.
- **A case carried over is in both sessions' files with the same id.** The connector writes each session as Stortinget gives it. A reader of two sessions counts a case once.
- **`provenance.source_sha256` differs on every fetch**, because the answer carries the time it was made. It identifies the bytes read and cannot tell whether the content changed.
- **`follow_up` is always null in the connector's records.** The source does not say whether the government has followed up a request. The status comes from the government's report, and the tracker puts it on the request (issue #56).
- **Laws passed are not in the decision list.** The list holds requests, budget decisions, general decisions and constitutional decisions. A law case is followed through `storting_case` and its status.

**Law origin (issue #70).** What `lovtidend` emits: one record (`type: law_origin`) per law in the Lovtidend packs, and one link per law decision its origin line names.

- **`law_origin`.** `id`, `type`, `law`, `legacy_id`, `header_says_regulation`, `dokid`, `title`, `short_title`, `ministry`, `published`, `date_in_force_raw`, `changes_laws`, `origin_text`, `citations`, `law_decisions`, `not_read`, `handling_text`, `proposed_by`, `provenance` (pack, pack checksum, file in the pack, and the field read).
- **One law file has a regulation's identifiers in its header.** `lti/2022/nl-20221021-085.xml` is a law by its title, its file name and its origin line, with `legacyID` `FOR-2022-10-21-85` and `dokid` `LTI/forskrift/2022-10-21-85`. The record keeps both as written, takes the date and number for `law:2022-10-21-85`, and has `header_says_regulation: true`.
- **`origin_text` is Lovdata's line, unchanged.** `citations` is the list of documents before its first full stop: `kind`, `number`, `letter`, `supplement`, `session`, `session_inherited`, `text`. A document written without a session takes the session of the next one that has it, and `session_inherited` says so. What the reader does not recognise is kept in `not_read` and nothing is made of it.
- **`law_decisions`** are the citations of kind `lovvedtak` and, before October 2009, `besl_o`, each with `stortinget_publication_id`. The id is built the way Stortinget numbers its publications; the connector does not ask Stortinget whether it exists.
- **`HAR_LOVVEDTAK`** (`law_decision_links.jsonl`). The law has this law decision. `type` `HAR_LOVVEDTAK`, `id` `link:` plus 20 hex characters of sha256(type, law, publication), `link_class` `asserted`, `method` `source_asserted`, `asserted_by` `lovdata`, `from` the law, `to` `storting:publication:{id}`, `decision_kind`, `number`, `session`, `session_inherited`, `evidence` the origin line, and `confidence` and `review_status` null. It is Lovdata's statement in the law's header. Nothing is inferred, and no link is written for a decision whose years are not one session.
- **A law can have more than one law decision** (four laws from 2001 and 2002 do), and one law decision can give more than one law.
- **Hard checks.** The run fails when a law has no origin line, when its line names no law decision, when a decision has no usable session, or when an id occurs twice. In the packs of 19 December 2026 all 3,103 laws pass.
- **Not covered.** Laws announced before 2001; anything from Stortinget's side, including whether the date of the decision equals the date of the law (issue #71); which section an act changes (issue #72).

**Government follow-up of requests (issue #56).** What `regjeringen` emits: one record (`type: government_follow_up`) per request a ministry reports on in the government's yearly report.

- **Fields.** `id`, `type`, `report`, `report_session`, `chapter`, `ministry`, `session`, `session_as_written`, `session_in_section`, `number`, `point`, `in_table`, `keyword`, `reporting_ends`, `status_as_written`, `status_heading`, `title`, `heading`, `request_text_in_report`, `follow_up_text`, `provenance` (the chapter's address and checksum).
- **`request_text_in_report` is the quote that comes first under the request's heading.** A quote after the ministry's text has begun is a committee remark or a proposal the ministry cites, and is part of `follow_up_text`.
- **`reporting_ends` is the ministry's own view.** True when the ministry's table says it ends its reporting on the request, false when it keeps reporting, null when the cell is empty. Stortinget's control committee decides afterwards whether it agrees; that is not in this source. No status is derived from the ministry's text.
- **`session` is the table's.** When the table names years that are not one session, the session of the section the text stands under is used, and `session_as_written` keeps what the table says. A row and a text that name different sessions are listed in the manifest.
- **`point`** is set when the row is one point of a request with several (`35-31`, `35.20`).
- **A row without text, and a text without a row, are both records.** `in_table` tells them apart; a text without a row has no status.
- **The manifest sets the tables against the report's own totals** (`against_the_reports_own_totals`) and lists rows without text, without status and without a session. None of these fails the run. A row whose number or status cannot be read, or an id that occurs twice, does.

**Law cases in full (issue #71).** What `python -m stortinget law-cases` emits: one `storting_law_case` per law case of a session, and per case of another type whose reference names a law decision (`case_type_code` and `case_type` say which; a law decision named by two cases must show as two), and one `storting_publication` per law decision and law remark Stortinget lists for the session.

- **`storting_law_case`.** `id` (the case's id, as in `storting_case`), `type`, `source_id`, `session`, `case_session`, `case_number`, `title`, `reference`, `finished`, `short_decision`, `procedure` (`code`, `name`), `publications`, `proposition_ids`, `law_decision_ids`, `law_remark_ids`, `law_decision_ids_in_reference`, `law_remark_ids_in_reference`, `reference_parts_not_read`, `case_type_code`, `case_type`, `events`, `votes`, `provenance` (the address of the case and of its votes).
- **`publications`.** `publication_id` (`storting:publication:{id}` with Stortinget's `eksport_id`, or null), `proposition_id`, `type_code` (the number in the JSON answer), `type_name` (the name the XML answer gives that number: 1 `regjering`, 2 `dok8`, 6 `innstilling`, 8 `lovvedtak`, 9 `lovanmerkning`, 10 `referat`; compared on 2026-12-19), `subtype`, `text`, `url`. A number without a name is kept, its name is null, and the run fails.
- **What the list holds and what the text names are kept apart.** `law_decision_ids` and `law_remark_ids` come from the list of publications. `law_decision_ids_in_reference` and `law_remark_ids_in_reference` are read from `reference`, where a range such as "Lovvedtak 91-96 (2024-2025)" gives one id per number. A document the text names is not thereby published.
- **`events`.** `step_number`, `step_code`, `step_name`, `step_not_relevant`, `code`, `date`, `order`, `reference`, in Stortinget's order. Stortinget does not document the event codes; they are kept as given and no meaning is added. No output of this project may call an event by a name the source does not give it. An event Stortinget dates to year 1 has `date` null.
- **`votes`.** `id`, `time`, `topic`, `adopted`, `for`, `against`, `absent`, `alternative_to`. Who voted what is not stored, and no person is. Stortinget's vote data starts in session 2011-2012; nothing is claimed about votes before that.
- **`storting_publication`.** `id`, `type`, `source_id`, `session`, `publication_type` (the list it came from: `lovvedtak` or `lovanmerkning`), `type_code`, `title`, `available`, `formats`, `provenance`.
- **Calls.** Two per law case plus three, with a pause that keeps the run under Stortinget's limit of 100 a minute. The manifest records `calls`.

**Section notes (issue #72, first part).** What `python -m law_graph_agent.section_notes` emits from the current-laws pack: one `section_note` per note Lovdata writes under a part of a law, and one link per act a note names.

- **`section_note`.** `id` (`section_note:{lov_id}:{position}`, the position of the note in the file), `type`, `law`, `parent_kind` (`section`, `chapter`, `future_section`, `document_change`, `document`), `parent_classes`, `parent_anchor`, `parent_node`, `text`, `starts`, `links`, `position`, `provenance`. A note under an element of another kind fails the run.
- **`parent_node` is looked up, not built.** It is the section's node when the graph of the same file has a section with that anchor, the law's node for a note under the document, and null otherwise. A note under a chapter has null, because chapters are not matched to graph nodes.
- **`links` in a note.** `href`, `kind`, `target`, `part`, `role`, `words_before`. `law` and `regulation` are current documents and get a target (`law:…`, `forskrift:…`); `part` holds what follows the document in the address (`/§28`). `historic` (`HIST/…`, an earlier version), `treaty`, `eu`, `preparatory_work` and `other` get no target.
- **`HAR_ENDRINGSLOV`** (`section_amendment_links.jsonl`). The part of the law has this amending act, by the note Lovdata writes under it. `id` `link:` plus 20 hex characters of sha256(type, part, act), `link_class` `asserted`, `method` `source_asserted`, `asserted_by` `lovdata`, `from` the part's node, `to` the act, `law`, `notes`, `note_starts`, `evidence` (the note), `confidence` and `review_status` null. One link per part and act, however often the note names it.
- **`role` is read from the words in front of the act** (`words_before` keeps them). `amending_act`: the part was changed, added or repealed "ved" or "med" this act. `changed_the_amending_act`: "som endret ved lov X", or "endret ved lov X" inside a parenthesis; X changed the amending act, not this part. `commencement`: "iflg. lov X" inside a parenthesis. `reference`: after "se", "sjå" or "jf.". `corresponds_to`: after "Svarer til". `not_read`: anything else. In a list, an act after a comma, "og", a closed parenthesis or acts written without a link has the role of the act before it at the same depth. "Som endret ved lov X" in the singular binds X only, and the next act takes up the role the list had; the plural "lover X, Y og Z" binds the acts up to and with the one after "og", and then the list's role comes back. The noun is read from the link's own text when Lovdata puts it there. The manifest counts the roles and lists the acts whose role was not read.
- **Only an `amending_act` gives a link.** No link is written for the other roles, for a link to a regulation (a commencement order), for a link to a section or chapter of another law, for `HIST/` and the other kinds, or for a note whose part has no node. Every act stays in the note's record.
- **Changed, added or repealed is not a field.** The link says the note names the act as one of the three; which one is in the note's own words (`note_starts`, `evidence`). Nothing says who wrote a change, and the list of acts under a part is not claimed to be complete back in time.
- **`section_history` and `amendment_coverage`** (`ogl_ontology.lawchain`) put these links next to the `law_origin` of each act. An act from before 2001 has `origin: not_in_lovtidend_packs`.

**Law changes (issue #72, second part).** What `python -m lovtidend changes` emits: one `law_change` per item in the markings Lovdata puts in an amending act (`data-change-part`, `data-add-new-part`, `data-move-part`, `data-repeal-part`).

- **`law_change`.** `id` (`law_change:` plus 20 hex characters of sha256(act, kind, path, the path moved to, occurrence)), `type`, `act`, `change` (`change`, `add`, `move`, `repeal`), `path` (as written), `document`, `unit_kind` (`section`, `chapter`, `part` or null for the whole law), `unit`, `steps` (`kind` and `value`: `ledd`, `setning`, `nummer`, `bokstav`, `avsnitt`), `heading`, `moved_to` (the same fields for the other end of a move, else null), `attribute`, `document_in_the_acts_list`, `provenance`.
- **One attribute can hold several items, separated by spaces.** Each is its own record. A move is `from;;to` and one record.
- **Lovdata does not document the format.** Only the shapes named in `lovtidend/changes.py` are read. An item of another shape gives no record and is listed in the manifest (`items_not_read`) with its file and value. Nothing is guessed from it.
- **The manifest says how it counts** (`attributes`, `items`, `changes`), gives coverage by year (`by_year`), and says that an act without markings has not thereby changed nothing. No act before 2022 has them.
- **`document_in_the_acts_list`** is false where the marking names a document the act's own header does not list. The record is kept and the manifest lists it; no link is written for it.
- **`ENDRER_DEL`** (`ogl_ontology.lawchain.change_links`). The act changes this part of a law, by Lovdata's marking in the act. `from` the act, `to` a section node of the law graph, `change`, `paths`, `changes` (the records behind it), `link_class` `asserted`, `method` `source_asserted`, `asserted_by` `lovdata`, hashed `id`. The section is looked up in the graph by law and section number and never built from the path. Each change gets a status (`section_in_graph`, `section_number_changed_since`, `section_not_in_graph`, `section_number_ambiguous`, `not_a_section`, `document_not_in_graph`, `document_not_listed_by_the_act`), and only the first gives a link. `section_number_changed_since` is given when the same act, or a later one, moves a whole section from or to that number in that law: the number may then mean another section than the one that has it today, so no link is written. The change is not followed through the move. The summary counts the statuses in all and per year of the act.

**Committee hearings (issue #74).** What `python -m stortinget hearings` emits: one `storting_hearing` per hearing of a session, and one row per hearing and case.

- **`storting_hearing`.** `id`, `type`, `source_id`, `session`, `written`, `committee` (`id`, `name`), `status_code` and `status` (`publisert`, `avlyst`), `hearing_type_code` and `hearing_type` (`komite`, `kontroll`), `state_as_written`, `start`, `input_deadline`, `request_deadline`, `sittings`, `cases`, `case_ids`, `programme`, `organisations_on_the_programme`, `inputs`, `provenance`. The code names are the ones Stortinget's XML answer gives; an unknown number fails the run. A date Stortinget has not set is null.
- **Oral and written hearings are separate records,** as Stortinget lists them. Input is asked for at `horingsinnspill` for an oral hearing and `skriftligInnspill` for a written one, and never the other way. A failed call stops the run; it is not an empty list.
- **`stortinget_hearing_cases_{session}.jsonl`** has one row per hearing and case (`hearing`, `case`, `written`, `session`, `committee`, `state_as_written`), so a hearing on several cases gives one row for each.
- **`programme`.** `day`, `order`, `time`, `kind`, `organisation_as_written`, `text_as_written`. `kind` is `organisation_with_named_speakers` for a line with a time slot and more than one part separated by `;`, whose first part is the organisation or, sometimes, an item on the agenda; `text_as_written` is the line exactly as the source gives it; otherwise `line`, and the reader does not decide whether a line alone is a heading or an organisation.
- **`inputs`.** `id`, `source_id`, `hearing`, `date`, `sender_kind`, `organisation_as_written`, `title`. The text of an input is not stored.
- **The sender of an input is shown only on a positive sign that it is an organisation.** The source's sender field is free text that the sender fills in, often a private person's name. `sender_kind` is `organisation` when the string, without case and spaces, is an organisation on a hearing programme of the session, or when it holds a word only an organisation's name has and neither a comma nor "ved"; `anonymous` and `private_person` when the source itself says so; `not_shown` otherwise. Only for `organisation` are `organisation_as_written` and `title` stored; for the others both are null. No name of a private person may be in any output. The rule errs towards not showing, so an organisation it does not recognise is not shown. The manifest counts inputs by `sender_kind`.
- **Organisations are strings as written.** Two spellings are two strings. Nothing is merged, and no organisation number is added. A count of strings is not a count of organisations.
- **No person-level output.** A programme line that names people is kept as source text in `text_as_written`. No field, id, index or count is made per person, in any record or manifest, and no lookup by name is built.
- **This is participation in the formal channel.** No output of this project may call it lobbying or influence.
**Consultation results (issue #76, first part).** What `ogl_ontology.lawchain.consultation_result_links` returns: one link per document a consultation page links to under "Høringsresultat".

- **`HAR_HORINGSRESULTAT`.** The consultation has this result, by the ministry's own link on its page. `from` the consultation, `to` the result, `target_kind` (`law`, `regulation`, `proposition_page`, `government_page`), `proposition_in_the_address`, `target_in_graph` (true or false for a law or regulation when the law graph was given; null otherwise and for a page on regjeringen.no), `direction` (`consultation_page_to_result`), `stated_on` (the page that states it), `href`, `text_as_written`, `link_class` `asserted`, `method` `source_asserted`, `asserted_by` `regjeringen`, hashed `id`, `confidence` and `review_status` null.
- **The target is named from the address alone.** A law or regulation on lovdata.no gets `law:…` or `forskrift:…`. A page on regjeringen.no gets `regjeringen:page:{id}`, the number in its address; this is not the `regjeringen:document:PRP…` id Stortinget gives a proposition, and the two are not joined here. For a proposition's page, `proposition_in_the_address` holds the number, letter and session the address writes. A link to a file gives no link and is listed.
- **Nothing is matched on titles, dates or names.** Many-to-many is kept: a consultation can state several results, and a result can be stated by several consultations.
- **A page without a stated result has no link, and that says nothing about what became of the consultation.** The section is filled in by hand. No output of this project may describe such a consultation as ended or as having no result; the words are "no result link stated on the page".
- **Only one direction is read.** A proposition's page that names its consultation is not read.

**`law_chain` (issues #70 and #71).** What `ogl_ontology.lawchain` returns: one row per `HAR_LOVVEDTAK` link whose law decision is from a session that was read from Stortinget.

- **The join is on the id of the law decision,** which Lovdata names for the law and Stortinget names for the case, in its list of publications or in the case's reference (`named_in` says which). Nothing is inferred.
- **`rows`.** `law`, `law_title`, `law_date` (the date in the law's id), `law_decision`, `decision_session`, `in_stortingets_list` (null when the session's list was not read), `cases`, `status` (`one_case`, `no_case_found`, `more_than_one_case`), `evidence`. A case read under two sessions is one case.
- **A link from a session that was not read is left out and counted** (`links_from_other_sessions`). Nothing is said about it.
- **Dates are not explained.** `events_on_the_laws_date` lists the codes of the case's events that carry the date in the law's id, and the summary counts them per code. That is a count, not a meaning.
- **`law_decisions_in_stortingets_list_that_no_law_names`** lists decisions Stortinget has published that no law in the Lovtidend packs names. The view does not say why.
**Consultations (issue #73).** What `python -m regjeringen consultations` emits: one record (`type: consultation`) per row of the CSV file regjeringen.no offers of all ministry consultations since 2009, read in one request.

- **Fields.** `id`, `type`, `page_id`, `url`, `title`, `ministry_as_named_today`, `sent`, `sent_as_written`, `deadline`, `deadline_as_written`, `year_sent`, `days_between_dates`, `deadline_length_days`, `length_status`, `days_as_written`, `days_as_written_raw`, `days_as_written_minus_days_between_dates`, `under_six_weeks`, `under_twelve_weeks`, `status_as_written`, `provenance`.
- **The length of a deadline is computed from the two dates.** The file's column `Dager` is kept as written and never used: in most rows it is one less than the number of days between the dates. The manifest counts the rows where the two agree and where they differ, and shows what `Dager` would have given.
- **`deadline_length_days` is null unless the deadline is after the date sent.** `length_status` says why (`deadline_before_sent`, `deadline_on_the_day_sent`, `a_date_is_missing_or_unreadable`). Such a row has no marks.
- **`under_six_weeks` and `under_twelve_weeks`** are true for a length under 42 and under 84 days. Exactly 42 days is not under six weeks. They are lengths. No output of this project may call one a breach, because the rules allow a shorter deadline for some matters and the file does not say which matters those are.
- **`ministry_as_named_today`** is the name the source gives now, for every year. It is not the ministry at the time.
- **`status_as_written`** is the source's label, kept by hand. The manifest counts the consultations sent three or more years ago that are not marked finished.
- **Hard checks.** The header must be the seven known fields; a row that is not seven fields, or whose address has no page id on www.regjeringen.no, or an id twice, fails the run.
- **Not covered.** Directorates and other agencies, consultations before 2009, and matters never sent on consultation.

**What a proposition says about consultations (issue #76, second part).** What `python -m regjeringen proposition-statements` emits: one record (`type: proposition_consultation_statements`) per proposition, with id `regjeringen:proposition:{PRP id}`, the id Stortinget's data links to.

- **Fields.** `id`, `type`, `proposition_id`, `url`, `cases` (the Stortinget cases that name it), `chapters`, `chapters_read`, `statements` (`chapter`, `paragraph_number`, `sent_as_written`, `deadline_as_written`, `passage`), `not_consulted_sentences`, `provenance`.
- **Only three shapes of address are requested:** the resolver `https://www.regjeringen.no/id/PRP…`, the proposition's page, and one chapter of it (`?ch=N`). `regjeringen.propositions.allowed` refuses every other address before it is sent. Requests go one at a time with the same pause and cache as for consultation pages.
- **A sending is read only where a full date stands beside it.** "I 2021 ble høringsinstansene invitert" is not read. A sentence that says a proposal has not been on consultation is counted in `not_consulted_sentences` and gives no statement.
- **`passage` is a short quotation** of the paragraph that states the sending. The rest of the proposition is not kept.
- **A proposition that is not laid out in chapters, or a chapter that cannot be read,** fails the run.

**Sections of law that put a duty on a kommune (issue #90).** What `python -m ogl_ontology.duties GRAPH.json --out DIR` emits: `kommune_duty_sections.jsonl`, one record (`type: kommune_duty_section`) per section of current law whose text has a kommune or fylkeskommune right beside a verb of duty ("kommunen skal", "skal kommunen", "fylkeskommunen har ansvaret", "kommunane pliktar"), and `kommune_duty_sections_report.json`.

- **A record is a candidate for an editor. It is not a service, and it is not a link.** No `HAR_LOVHJEMMEL` or other link is written from it. `review_status` is `unreviewed` on every record.
- **Fields.** `id` (`kommune_duty:` plus the section's own id after `section:`), `type`, `method` (`subject_beside_duty_verb`), `method_version`, `section`, `section_number`, `section_title`, `chapter_title`, `law`, `law_title`, `eli`, `levels` (`kommune`, `fylkeskommune`), `statements` (`paragraph`, `paragraph_kind`, `words`, `order` (`subject_first` or `verb_first`), `levels`, `followed_by_not`, `sentence`), `every_statement_followed_by_not`, `also_states_a_right`, `variety_from_words` (`nn`, `nb`, `unclear`), `review_status`.
- **What is read.** Laws in Lovdata's folder `nl`, without acts that only change, repeal or put into force other laws, and without sections the pack marks as repealed. Regulations are not read.
- **What the reader cannot see.** A duty written in the present tense ("kommunen gir tilskudd"), in the passive ("besørges av kommunen"), with words between the kommune and the verb ("skal alle kommuner ha"), or on a body of the kommune (kommunestyret, barnevernstjenesten). And a section that gives a person a right without naming a kommune ("har krav på økonomisk stønad").
- **Measured on 19 December 2026 by two readers: the builder session, which wrote the method, and the QA session, which read the same sections without the builder's answers.** The reader marks 416 sections in 81 laws. Figures are given as builder / QA.
  - Of 80 drawn marked sections, 70 / 71 put a duty on a kommune (0.88, range 0.79 to 0.93 / 0.89, range 0.80 to 0.94), and 24 / 23 of the 80 are a service to persons.
  - Of 60 drawn unmarked sections with the letters `kommun`, 6 / 5 put a duty on a kommune all the same.
  - Multiplied up, the reader marks 0.64 (range 0.47 to 0.79) / 0.69 (range 0.50 to 0.84) of the duty sections that name a kommune. That range moves only with the unmarked sample.
  - Of the 19 sections chapter 7 of the KOSTRA guide cites, 5 / 6 put a duty on a kommune and 3 of those are marked. Both readers found 3 more that give a person a right with no duty in words; none of those is marked.
  - The readers agree on duty in 168 of the 170 drawn sections (kappa 0.98) and on duty and kind in 157. On the 19 guide sections they agree in 18.
- **The order of work.** The reader was committed; then the draw of the three groups and the two questions; then the builder judged the sections. The citations from the KOSTRA guide and the mark `gives_a_right_without_a_duty_in_words` came in the same commit as the builder's answers, not before the judging. The reader was not changed after a section was judged. A changed reader needs a new draw.
- **`core/ontology/lab/duty_pattern_test/`** holds the draw (`sample.json`), the questions (`README.md`), the citations read from the KOSTRA guide (`kostra_guide_citations.json`, licence not verified, citations only) and each reader's answers. Both readers are AI sessions. No lawyer has judged a section.

**Sections of law that give someone a right (issue #92).** The same command also writes `right_sections.jsonl`, one record (`type: right_section`) per section of current law with the words of a right ("har rett til", "har krav på", "har rett og plikt til", or "rett til" alone in the text or the heading), and `right_sections_report.json`.

- **A record is not a service and not a link.** `review_status` is `unreviewed` on every record.
- **`candidate` is true** when the section has the words of a right, not only in a denial, and either the duty reader marks at least three sections of the same law or the section itself names a kommune. The words of a right do not say who must give what the right is to; the law around the section is the only sign this reader has.
- **Fields.** `id` (`right:` plus the section's own id after `section:`), `type`, `method` (`words_of_a_right`), `method_version`, `section`, `section_number`, `section_title`, `chapter_title`, `law`, `law_title`, `eli`, `forms` (`has_a_right`, `names_a_right`, `in_heading`, `denies_a_right`), `statements` (`paragraph`, `paragraph_kind`, `words`, `form`, `sentence`), `names_a_kommune`, `kommune_duty_sections_in_law`, `also_marked_by_the_duty_reader`, `candidate`, `variety_from_words`, `review_status`.
- **Measured on 19 December 2026 by two readers: the builder session, which wrote the method, and the QA session, which read the same sections without the builder's answers.** 3,815 sections have the words of a right and 394 are candidates. Figures are given as builder / QA.
  - Of 80 drawn candidates, 46 / 55 give someone a right, in 22 / 27 a kommune or fylkeskommune must give it (0.28, range 0.19 to 0.38 / 0.34, range 0.24 to 0.45), and 15 / 21 are a service to persons.
  - Of 50 drawn sections with the words of a right that are not candidates, 0 / 0 is a right a kommune must give (range 0 to 0.07, which over 3,388 such sections still allows up to about 240).
  - Of 40 drawn sections that neither reader marks, in laws where the duty reader marks at least three, 0 / 1 gives such a right and 2 / 2 make a kommune give persons something in other words.
  - Of the rights a kommune must give, the duty reader also marks 6 of 22 / 10 of 27.
  - The readers agree in 164 of 170 sections on "a right that a kommune must give" (kappa 0.86).
- **An open question the two readers answered differently.** A section that says the kommune must meet a right given elsewhere ("Fylkeskommunen skal oppfylle retten til … for innsette i fengsel"): the builder wrote no, because the section only points to the right; QA wrote yes, because it names who must give it. Five of the six differences are this one question (opplæringslova §§ 28-4 and 28-5, tannhelsetjenesteloven § 1-6, barnehageloven § 19 a, pasient- og brukerrettighetsloven § 7-8). The sixth is matrikkellova § 16. Neither reader's answers were changed. The question must be settled before the labels are used to pick service candidates.
- **Seen after the count, and not acted on.** Where the words are "har rett til" or "har krav på", 21 / 24 of 47 drawn candidates are a right a kommune must give. Where "rett til" only stands alone or in the heading, 1 / 3 of 33. A narrower reader would need a new draw.
- **Two faults in the reader, found by QA and left in, because a changed reader needs a new draw.** "Rett og plikt til" is read only after "har", so 13 sections with those words are not marked (privatskolelova § 3-2 is one). And "har … krav til" is read as a right, which it is not; 4 records have it, none is in the sample, and none is a candidate for that reason alone.
- **The order of work.** The reader was committed, then the draw and the questions, then the sections were judged. The builder says the number three was set from counts per law, and the nine seen sections taken out, before any section was judged; both stand in the first two commits, but the history cannot show that no section had been read by then.
- **`core/ontology/lab/right_pattern_test/`** holds the draw, the questions and each reader's answers. Both readers are AI sessions. No lawyer has judged a section. Who must give what a right is to is often not in the section; the readers used the rest of the law and may be wrong.

**Proposed service types (issue #94).** What `python -m ogl_ontology.services GRAPH.json --out DIR` emits: `service_types.jsonl`, one record (`type: service_type`) per service a kommune or fylkeskommune gives people, as proposed in `core/ontology/ogl_ontology/services/data/service_types.json`; `service_types_report.json`; and `service_types_review.md`, the same proposals as a page for the owner.

- **Every entry is a proposal.** The owner said on 19 December 2026: the builder drafts and proposes with a rationale. The owner also said the field is not theirs to judge, and that the release will have a screen for the review. So `review_status` is `unreviewed` until a person who knows the field, named by the owner, has decided and the decision stands in `service_type_reviews.json` with `by` (who decided) and a date. A role is enough in `by`; the file is public, and a reviewer's name is written only when that person has agreed; then it is `accepted` or `rejected`, with `reviewed_by` and `review_date`. No AI session adds a decision. An entry that is not accepted is not shown as a fact anywhere, and no figure is joined to it. Who the reviewer is has not been decided.
- **It is `link_class: curated`**, like the hand-written service areas: written by an editor who read the law, stated by no source, scored by no method (`confidence` null). `method` is `editor_reading_of_the_law`, `proposed_by` `builder session (AI)`.
- **Fields.** `id` (`service_type:{slug}`), `type`, `label_nb`, `level` (`kommune`, `fylkeskommune`, `kommune og fylkeskommune`), `recipients_nb`, `legal_basis` (per section: `ref`, `role`, `law`, `law_title`, `section_number`, `section`, `status`, `marked_by`), `kostra_functions`, `service_area`, `rationale`, `open_point`, `link_class`, `method`, `confidence`, `proposed_by`, `drafted`, `review_status`, `reviewed_by`, `review_date`, `review_note`, `every_section_found`, `found_by_a_reader`.
- **`role` says what the section does for the service:** `right` (gives a person the right), `duty` (says the kommune must give it), `responsibility` (says who must meet a right or carry a task), `procedure`, `may` (lets the kommune give it), `purpose`.
- **Written by hand: the name, who gets it, which sections and their roles, the KOSTRA functions, the reason. Worked out by code: `section`, `status` and `marked_by`.** `marked_by` says whether the duty reader or the rights reader marks the section (`duty_reader`, `rights_reader`, `rights_reader_words_only`); it is never typed. A cited section that is not found in force in the law graph fails the run.
- **KOSTRA functions are codes from SSB Klass classification 277, without their texts.** Those of the seven hand-written service areas come from `service_area_costs.csv`. The rest are the builder's reading of the function names, not checked line by line against the KOSTRA guide. The licence for Klass content is not verified.
- **On 19 December 2026:** 49 proposals (35 kommune, 6 fylkeskommune, 8 both), resting on 86 sections, all found in force. The duty reader marks 53 of the sections and the rights reader 48; 5 are marked by neither and 1 only has the words of a right. Two services rest only on sections no reader marks: folkebibliotek and midlertidig botilbud. 45 have KOSTRA functions, 8 match a hand-written service area, 19 carry an open point. None is reviewed.
- **What the draft does not cover.** It goes through 17 laws where the queue is densest and says which. **A law gone through is not covered in full:** the editor picked the services the queue and the law's own lists make plain and has not checked that every service of each law has an entry. Known to be missing from helse- og omsorgstjenesteloven § 3-2: svangerskaps- og barselomsorgstjenester, medisinsk nødmeldetjeneste, and utredning, diagnostisering og behandling other than the fastlege. Plan- og bygningsloven, kommuneloven, folkehelseloven and the rest of the queue are not gone through. Grants to private barnehager, case handling and the kommune's own running are left out on purpose. No lawyer has read it.

**The date method is under test and makes no link (issue #76, second part).** `ogl_ontology.lawchain.consultation_dates.match_statement` points a dated statement to a row of the consultation index: by deadline and sending date, then by sending date and a shared word in the title. `core/ontology/lab/run_consultation_date_test.py` counts it against the labels in `core/ontology/lab/consultation_date_test/labels.json` and writes `consultation_date_test.json`.

- **No suggested link between a consultation and a proposition is published.** The count is a measurement. A link type for it does not exist in this contract, and none may be emitted before the owner has decided on the measured result.
- **The labels are readings by people.** For each of 70 sampled propositions: the consultation pages the proposition says its proposals were sent on, the consultations it names that are not in the index, and whether it states that none was held. "No consultation held" and "not found in the index" are different labels. A consultation the text only refers to is kept apart and is not in the label.
- **The count is on the sample the method was written from, and decides nothing by itself.** The method was written by a reader who had already read the sampled propositions. The count is on that same sample and is not an estimate for propositions the method has not seen. A decision to publish suggested links needs a count on a fresh sample, drawn and labelled before the method is touched again.
- **The one-reader group.** In the one-reader group the reader is also the author of the method. Recall there (0.97, against 0.82 where two readers agreed) is the figure most likely to be too high.
- **The order of work: the method was committed; a first run found 4 pages right and missed 72, because the reader of propositions read one chapter of each; the reader was fixed and the method left as it was; the second run gave the count; no variant was tried after a score.**
- **The count is reported in three groups:** propositions two readers agreed on, propositions one reader labelled, and propositions with many unrelated subjects. Each share is given with its counts and a range.

**Consultation pages (issue #75).** What `python -m regjeringen consultation-pages` emits: one record (`type: consultation_page`) per consultation page read, with the consultation's id.

- **Fields.** `id`, `type`, `page_id`, `url`, `title`, `ministry_on_the_page`, `date_on_the_page`, `subjects`, `status_box_as_written`, `case_reference_as_written`, `ministry_case` (`ministry`, `number`), `sections`, `result_links`, `paper_links`, `invited_lines`, `has_a_list_of_responses`, `responses`, `provenance`.
- **Only two shapes of address are requested:** the consultation page, and its list of responses (`?showSvar=true`, with `&page=N`). `regjeringen.pages.allowed` refuses every other address before it is sent, the address of a single response (`?uid=`) among them. Requests come one at a time with a pause, from a cache on a rerun, with a wait on 429 and a stop at a challenge page. The manifest lists every address requested.
- **`ministry_case`** keeps the case number with the ministry. The number alone is not a key.
- **`result_links`** are the links the ministry puts under "Høringsresultat" on the page (`href`, `text`). They are what step 7 of the law chain reads as stated links.
- **`responses`.** `responses_counted`, `responses_stated_by_the_page`, `counted_equals_stated`, `responses_by_sender_category`, `list_pages_read`. The categories are the source's own words. A category is a count of responses, not of organisations, and the list is not claimed to be complete.
- **No name of a sender, no address of a response and no text of a response is kept,** in any record, manifest or log, or in a test fixture. The bodies invited to answer are counted (`invited_lines`), not listed. The cache of fetched pages holds what the site served and stays outside the repository.
- **A page with a layout the reader does not know** is listed in the manifest and nothing is read from it; that fails the run. So does a stop at a challenge page.

**`storting_tracker` (issue #53).** What `ogl_ontology.storting` returns for the cases and decisions it is given. It is written only when the caller asks for a file.

- **`requests`**: every request to the government, with `law_mentions`, `chapters_in_text`, `follow_up` and `follow_up_status` (both null unless the report is given). **`law_cases`**: every case of type `lovsak`, once, with `status`, `sessions` and the `law_mentions` in its title. A case listed under two sessions keeps the record of the last session given. `case_rows`, `cases` and `cases_in_more_than_one_session` say how many there were. **`by_law`**: per law, the requests and law cases that name it by a unique name.
- **Follow-up (issue #56).** When the caller gives `government_follow_up` records, a request is found in the report by its session and number. That is the number both sources write, so the join is asserted by the sources and carries no `confidence`. `follow_up` lists what each ministry reports (`id`, `report`, `ministry`, `point`, `keyword`, `reporting_ends`, `status_as_written`, `follow_up_text`, `source_url`). `follow_up_status` is `wording_differs` (see the wording check), `reporting_continues` (at least one ministry or point keeps reporting), `ministry_ends_reporting`, `in_report_without_status`, `not_in_report`, or `after_the_report` (the request is from the session the report was presented in, or later). When two reports are given, the newest one that lists the request decides.
- **The wording check.** Each entry in `follow_up` has `wording` and `share_the_same`: the request as the report quotes it against Stortinget's text, compared on letters and digits. `same`; `same_start` (one stops where the other goes on, as when the report quotes only up to a list); `close` (at least 0.9 the same, which is what bokmål against nynorsk of one request gives); `differs`; `no_text_in_report`; `one_point_of_the_request`. A request with an entry that `differs` gets `follow_up_status: wording_differs` and neither of the ministry's two statuses, because the report may have another request under that number (it has two requests under each other's numbers in 2026-2027). The entries are kept for a person to read. An entry named in `ogl_ontology/storting/data/reviewed_wording.json` has been read by a reviewer as the same request in other words: it keeps `wording: differs`, carries `wording_reviewed` (`finding`, `reviewed_on`, `reviewed_by`), and does not take the request's status away. The list is keyed on the id of the report's record, says who reviewed each entry, and is counted in `follow_up_report.wording_differs_but_reviewed_as_the_same_request`. `follow_up_report` has the counts, the requests that differ, and report rows that match no request. The lab script refuses a `--follow-up` file whose manifest says `ok: false`, and warns when the manifest is missing; `follow_up_report.files` records what it found.
- **A law mention is a name found in text** (`type: storting_law_mention`): `name_in_text`, `match`, `law`, `law_title`, `candidates`, `times`, `sections`. It is not one of the four link classes and it carries no `confidence`. It says the text writes the law's name. It does not say the decision changes the law, and nothing is inferred from the subject of a request.
- **Which names.** A law's `short_title` up to " – ", when it ends in "lov", "loven" or "lova", in bokmål and nynorsk endings and the genitive, without a language note such as "(bokmål)" after it, so that "Grunnloven (bokmål) – Grl." gives Grunnloven, Grunnlova and Grunnlovens; and its `title` when it starts with "Lov om", without the names Lovdata puts after it in parentheses or square brackets, which are used as names too. Amendment acts ("Endringslov til …") give no name. Regulations are not matched.
- **`match: ambiguous`** when two laws in the graph share the name, which happens when an old law and the law replacing it are both in the pack. `law` is then null, both are listed in `candidates`, and the mention is left out of `by_law`.
- **`sections`.** A section number written straight after a unique name (`privatskoleloven § 2-1`) is looked up in the graph: `number`, `section`, `in_graph`. Only the first number after the name is read, and a section after an ambiguous name is not read.
- **`chapters_in_text`.** Chapters written as "kap. 2440" in running text, with the first post named after them.
- **`budget_check`.** For one budget year: each chapter and post in Stortinget's `appropriations` against `adopted` on the `state_budget_line` for the same year. `posts_in_decisions`, `equal`, `differs` (both amounts and the decisions), `not_in_dfo`, `dfo_posts_not_in_decisions` (counted over posts with an adopted row), `dfo_posts_added_during_the_year` (posts without one, not expected in the decisions), `post_rows_without_amount_in_decisions`, `rows_for_other_years`. DFØ writes income as a negative amount and Stortinget as a positive one, so income is compared without its sign. A decision is taken to be for the year its title or text names; one that names no single year is not checked.

**`impact_query` (issue #18, without cost).** What `ogl_ontology.impact` returns for one law or section. It adds no new link; it follows the ones above. It is written only when the caller asks for a file.

- **`query`.** `input`, `document`, `eli`, `section_number`, `section` (the law-graph node, looked up, or null), `in_current_laws`, `scope` (`section` or `law`), `status` (`ok`, `not_a_law_reference`, `law_not_in_current_pack`, `section_not_found_in_law_graph`).
- **`regulations`.** Regulations with a `basedOn` edge into the law: `id`, `title`, `eli`, `match`, `based_on_sections`.
- **`services`.** Catalogue services with an asserted `HAR_LOVHJEMMEL` link to the law: `id`, `uri`, `link_class`, `match`, `links`.
- **`service_areas`.** Service areas whose `GJELDER_GRUPPE` link rests on the law: `id`, `label`, `level`, `link_class` (`curated`), `review_status`, `match`, `groups`.
- **`people`.** `status` (`ok`, `no_service_area_rests_on_this`, `no_profiles`) and `explanation`. It says why `kommuner` is empty when it is.
- **`kommuner`.** One row per kommune with people figures: the groups of the service areas that match what was asked, each with `service_areas`, residents registered and projected (main alternative), `change_pct`, and the measures with SSB's users and the full `estimate` object (`method`, `alternative`, `is_ssb_figure: false`, `users`).
- **`totals`.** Counts, and per group the sums over kommuner. A measure's sum covers only the kommuner where SSB gives a figure (`kommuner_with_figure`). SSB withholds small counts, so the sum is below SSB's figure for the country wherever a kommune is missing: 32,078 against 37,278 for users of institutions aged 67+ in 2025, with 186 of 357 kommuner. The sum is not a figure for the country, and neither is the estimate summed the same way. The page in `site/` shows SSB's own figure for the country, which `site/build_data.py` reads from the users connector's manifest into `national_users` (`users`, `year`, `table` per measure), and shows no estimate for the country unless every kommune has a figure (issue #61).
- **`match`.** `section`: a section was asked about and the hit names it. `law`: the whole law was asked about. `same_law`: a section was asked about and the hit names another part of the same law, or the law as a whole; this is weak and must be shown as such.
- **People figures never come through `same_law` hits.** A service area that rests on another section of the law is listed, but its groups are not counted.
- **`not_answered`** lists what the record does not cover. Today: cost.
- **An empty `kommuner` list does not mean that no kommune is affected.** A national law applies in all of them. Rows are written only where the project has people figures for what was asked; `people` says which case it is.

**`service_legal_link`.** What the connector (PR #21) emits for legal links the catalogue states. `HAR_LOVHJEMMEL` records are derived from these:

| Field | Value |
| --- | --- |
| `id` | `link:` plus 20 hex characters (section 2) |
| `type` | `service_legal_link` |
| `service_id` | the service record id |
| `service_uri` | the service URI the catalogue published |
| `pattern` | `rule_chain`, `direct_url`, `legal_resource`, or `rule_without_legal_resource` |
| `predicate` | the property on the service (`cpsv:follows` or `cv:hasLegalResource`) |
| `rule_uri` | the `cpsv:Rule` URI, or null |
| `legal_resource_uri` | the legal-resource URI, or null |
| `legal_resource_title` | labels by language, or `{}` |
| `target_url` | the URL the link points at |
| `target_eli` | pack lookup for a law, otherwise null |
| `target_in_current_law` | `parsed.in_current_laws`: true or false for a law, null for a regulation or an unparsed URL. false means the law is not in the pinned current-laws pack (missing or repealed) |
| `parser` | `lovdata` when a URL was parsed, otherwise null |
| `parsed` | `lovdata_doc`, `lov_id`, `section_raw`, `granularity`, `in_current_laws`, `target_eli`, `law_graph_id`. Empty object when the URL was not parsed |
| `asserted_by` | `source` |
| `provenance` | the same provenance object as the service |

The connector copies source facts only. It does not infer, suggest, or fill gaps. A suggested lovhjemmel, when a later branch adds one, is a different record and must carry `method`, `confidence` (0–1), `evidence`, and `review_status` (`unreviewed`, `accepted`, `rejected`). Suggested links are never presented as facts.

## 5. Provenance and validity

The draft's single flat object is not what the code writes. Record the shape below.

**Service and service-legal-link (PR #21).** Nested `provenance`:

**Links a reader can open (issue #64).** An identifier is not always an address.

- **`uri` on a service is the identifier the catalogue published.** It is not a link: 1,602 of 1,610 are on `platform.altinn.no/resourceRegistry/…` and answer 404 in a browser. `catalogue_page` is the page about the service on data.norge.no (`https://data.norge.no/nb/services/{id}`), built from the id of the catalogue's own record of the service. It is null when the catalogue gives no record id, more than one, or one not shaped like the ids the pages use. All 1,610 had a page on 19 December 2026.
- **`provenance.source_url` is where the data was fetched.** For the catalogue that is a SPARQL endpoint, which answers a query and says 404 when opened without one. `provenance.source_page` is a page about the source a reader can open (the dataset page on data.norge.no), or null.
- **The ELI of a law or regulation is its identifier.** Opened in a browser, `https://lovdata.no/eli/…` shows a table of metadata that Lovdata marks as a beta, not the text. `ogl_ontology.ids.document_url` gives the address for reading: `https://lovdata.no/dokument/{dokid}`, with `/§{number}` for a section. `dokid` is the document path Lovdata writes in the header of every pack file; the law graph and `regulations.jsonl` carry it, and the impact query passes it on for regulations. The folder cannot be worked out from the id: of the 5,276 documents in the regulations pack, 3,572 lie under `SF/forskrift`, 1,435 under `DEL/forskrift` (delegations), 186 under `INS/forskrift` (instructions) and 83 under `STV/forskrift` (Storting resolutions). A document without a `dokid` of that shape gets no link. A test holds the address to the `dokid` of every document in both packs. Nothing is checked against lovdata.no: Lovdata's robots.txt disallows automated access, its terms forbid bulk download there, and it answers 200 with an error page for an address that does not exist. No test and no CI job may request a lovdata.no page.
- **Derived records say when their inputs were fetched.** `kommune_user_groups` and `kommune_service_costs` keep `sources` (table ids) and add `source_details`: per SSB table `table`, `link` (`https://www.ssb.no/statbank/table/{number}`), `retrieved_at` and `table_updated` (when SSB last changed the table). Curated group links have no source fetch; they carry the legal basis they rest on.
- **DFØ replaces its file in place every month**, so `source_url` there names the address and not the content. The checksum in the manifest is what identifies the file that was read.

```json
{
  "source": "fdk",
  "source_url": "https://sparql.fellesdatakatalog.digdir.no",
  "source_page": "https://data.norge.no/nb/datasets/1c1bea60-90de-3f52-9b2f-0329386a1013",
  "source_uri": "https://platform.altinn.no/resourceRegistry/ssb-vedtak",
  "retrieved_at": "2026-12-18T12:00:00Z",
  "query_sha256": "...",
  "licence": "CC0-1.0",
  "licence_verified": false,
  "attribution": "Digitaliseringsdirektoratet, Felles datakatalog (data.norge.no)"
}
```

`validate` requires `source`, `source_url`, `source_uri`, `retrieved_at`, and `query_sha256`. The key is `licence`, not `license`. There is no `source_ref`, `source_sha256`, `valid_from`, `valid_to`, or `valid_from_raw` on these records. The snapshot checksum of a generated file is `outputs.<name>.sha256` on the manifest. The JSON above is what main emits for FDK (`CC0-1.0`, `licence_verified` false). PTV emits the same licence string and the same `licence_verified` false. Section 6 records that. An unknown source leaves `licence` null rather than guessing.

**Law and forskrift nodes.** Top-level fields, not a provenance object. `valid_from` and `valid_to` are null or `YYYY-MM-DD`. `date_in_force_raw` keeps the header text verbatim (the draft's `valid_from_raw` name is not used). A multi-date or prose header, including "Kongen bestemmer", leaves `valid_from` null. Those dates are not copied onto sections or edges. HOL fixture: `date_in_force_raw` is `2012-01-01, 2012-07-01, 2014-04-01, 2016-01-01`, and `valid_from` is null. `meta.input_sha256` is the hash of the input document. There is no transaction-time column in schema 1.3.0.

Dates come only from the source and are never guessed. Unknown stays null.

## 6. Licences

**Emitted.** FDK and PTV both record `licence` `CC0-1.0`. `licence_verified` stays **false** until Digdir and DVV confirm in writing (requested). Read `CC0-1.0` as the value in the files. `licence_verified: false` means that written confirmation is still outstanding. This is the catalogue licence for records the connector copies. It is not a decision to republish the law graph.

Checked 18 December 2026:

- **FDK.** [Tjenestebeskrivelser på data.norge.no](https://data.norge.no/nb/datasets/1c1bea60-90de-3f52-9b2f-0329386a1013) states **Lisens: Creative Commons CC0 1.0 Universal**. Its RDF `dct:license` is [`http://publications.europa.eu/resource/authority/licence/CC0`](http://publications.europa.eu/resource/authority/licence/CC0). That dataset is part of [Felles datakatalog](https://data.norge.no/nb/datasets/134eae07-31bb-3449-8c58-55c8829bd787). The parent dataset's distribution says **Lisens: Ikke oppgitt**, and its RDF has no `dct:license`. The connector's evidence string cites the service-description page and records that the parent says Ikke oppgitt.
- **PTV.** [Suomi.fi Finnish Service Catalogue](https://avoindata.fi/data/en/dataset/palvelutietovaranto) states a CC0 waiver ("has waived all copyright and related or neighboring rights"). The PTV terms of use dated 3.9.2026, section 7 (*Palvelun omistus- ja muut immateriaalioikeudet*), say the published data "annetaan jatkohyödynnettäviksi CC0-lisenssillä". The terms PDF is [Käyttöehdot, 3.9.2026](https://cdn.verkkopalvelu.suomi.fi/files/Kayttoehdot_Suomi.fi_palvelutietovaranto_2026_julkaistava_versio-5e0ae55ade279e9918960fc3b2d137f3.pdf), linked from the [terms page](https://kehittajille.suomi.fi/palvelut/palvelutietovaranto/palvelutietovarannon-kayttoonotto/kayttoehdot).

Main `deec653` (PR #28) emits `CC0-1.0` with `licence_verified: false`:

| Place | What it records |
| --- | --- |
| `core/connectors/public_services/public_services/sources/fdk.py` | `licence_claimed="CC0-1.0"`, `licence_verified=False` |
| `core/connectors/public_services/public_services/sources/ptv.py` | `licence_claimed="CC0-1.0"`, `licence_verified=False` |
| `core/connectors/public_services/tests/test_ptv.py` | asserts `provenance.licence == "CC0-1.0"` and `licence_verified` is false |
| `core/connectors/public_services/README.md` licence table | FDK and PTV both "CC0-1.0 (claimed)", verified no |
| `docs/lab/public-services-lab-2026-12-18.md` | catalogue licences recorded as CC0-1.0, `licence_verified: false` |
| `data/derived/services/fdk_services.manifest.json` | `licence.claimed` `CC0-1.0`, `licence.verified` false |

The PTV terms also reserve DVV's right to change the open-data licence. Written confirmation from Digdir and DVV is still outstanding, so `licence_verified` stays false.

**Stortinget.** [The terms of the data service](https://data.stortinget.no/om-datatjenesten/bruksvilkar/) say use follows the Norwegian Licence for Open Government Data (NLOD) in force at any time, without giving a version number, and set a limit of 100 calls a minute. Read on 19 December 2026. The manifest records `licence.claimed` `NLOD` with that page as evidence.

**Norsk Lovtidend.** The contract records NLOD 2.0 for Lovdata's open packs. The page that describes the Lovtidend series, `https://api.lovdata.no/publicData`, read on 19 December 2026, names no licence in its text, so the `lovtidend` manifest records `licence.claimed` `NLOD 2.0` and `licence.verified` false. The laws themselves are documents from a public authority (åndsverkloven § 14).

**regjeringen.no.** The site states terms of use for pictures and video only (read on 19 December 2026). The report read for issue #56 is a white paper, a document from a public authority, which åndsverkloven § 14 leaves without copyright. That is this project's reading of the law and not a statement from the source, so the manifest records `licence.claimed` `no licence stated` and `licence.verified` false.

**Lovdata packs.** The free public packs (gjeldende lover and sentrale forskrifter) are under [NLOD 2.0](https://data.norge.no/nlod/en/2.0), which requires attribution of the source. Åndsverkloven § 14 leaves the text of statutes, regulations, and decisions outside copyright for reuse of the text itself. Åndsverkloven § 24 and HR-2019-1725-A leave Lovdata's curated database arrangement protected. Build from the NLOD distributions and this repository's own structuring. Do not copy that database arrangement. See [`docs/architecture.md`](../architecture.md). Law-graph nodes do not carry a `licence` field. This contract does not add one.

## 7. RDF vocabularies

PR #21's `vocab.py` uses these IRIs. JSON and N-Triples are what the connector writes. A Turtle projection that is not a copy of the source triples is not implemented.

- **ELI** `http://data.europa.eu/eli/ontology#` for legal resources. Canonical Lovdata URLs are in section 2.
- **CPSV-AP** `http://purl.org/vocab/cpsv#` (`cpsv:PublicService`, `cpsv:follows`, `cpsv:implements`). **CPSV-AP-NO** also uses `https://data.norge.no/vocabulary/cpsvno#` (`cpsvno:Service`) and Core Public Organisation Vocabulary `http://data.europa.eu/m8g/` (`cv:hasCompetentAuthority`, `cv:hasLegalResource`, `cv:ownedBy`). The pinned SHACL file is CPSV-AP-NO 1.2.0 (`cpsv_ap_no_version`).
- **DCAT** `http://www.w3.org/ns/dcat#` (`dcat:keyword`). DCAT-AP-NO is the specification at data.norge.no. The connector does not emit `dcat:Dataset` or `r5r:applicableLegislation`.
- **SKOS** `http://www.w3.org/2004/02/skos/core#` for concept labels. The current Digdir concept standard is [SKOS-AP-NO-Begrep](https://data.norge.no/specification/skos-ap-no-begrep), not a page at `…/specification/skos-ap-no` (that URL 404s). No KOSTRA or budget concept list is emitted.
- **OGL-CORE** `https://w3id.org/ogl/core#` remains a placeholder. It is not in the code. The owner decides the final namespace.

## 8. Repository conventions

1. **One builder per branch.** The builder is the agent that creates the branch. The pushing agent is that same builder, and the only agent that pushes to the branch. Anyone else leaves review comments. New work goes on a new branch. Do not push to another PR's branch. CI does not enforce this.
2. Branch naming: `claude/<issue-number>-<short-slug>` for the Claude track, `cursor/...` for the builder.
3. PRs target `main`. One issue per PR. The Claude track never edits `core/agents/law_graph_agent/`. Changes to `core/ontology/` or this contract need a comment from both tracks.
4. Tests: unit tests on small fixtures in the repo. A data check on a real download writes a metrics JSON into the PR description. Do not commit source files over 5 MB or anything with personal data.
5. CI must be green. The OGL QA bot reviews every PR. The standing rule is that the QA bot merges on its own PASS. The draft said nothing is merged without the owner's approval. That sentence conflicts with the standing rule. Which of the two applies is the owner's decision. This contract does not settle it.
6. PR description: issue number, what changed, metrics on real data when a connector ran, known gaps, and any deviation from the proposal with its evidence.

## 9. Overlap with the project notes

[`docs/notes/project-knowledge-base.md`](../notes/project-knowledge-base.md) is reference material. This section is where that file and this contract describe the same thing. The contract follows the code.

| Topic | Notes file | What the code does |
| --- | --- | --- |
| Graph store | Says PostgreSQL 17 is the store on main, preliminary pending a benchmark rerun. | main emits JSON. No PostgreSQL or Oxigraph store is in the repository. The benchmark scripts and the corpus results of 19 Dec 2026 are in the repository (issue #37); they compare engines and do not make any of them the store. |
| SHACL in CI | Says pyshacl is the CI and publication gate. | The law-graph SHACL shapes and `shacl_validate.py` are on main and exercised by `core/agents/law_graph_agent/tests/test_shacl_gate.py` in CI. The in-parser `schema.yaml` validator still runs on every parse. No SHACL shapes exist for cross-layer links (issue #19). |
| LLM | Says an LLM is used only for hard cases. | `law_graph_agent` does not call a model. It is structure-only. A residual LLM is a plan in `docs/architecture.md`, and vLLM is listed there as not yet exercised. |
| Suggested lovhjemler | The architecture note, which the notes point at, proposes suggesting lovhjemler for unlinked services. | Only links the source asserts are emitted: `service_legal_link` (`asserted_by: source`) and the `HAR_LOVHJEMMEL` records resolved from them (`link_class: asserted`). Suggested links are not written. |
| Transaction time | Says the temporal model on main is dual-track, transaction time and valid time. | Schema 1.3.0 has `valid_from`, `valid_to`, and `date_in_force_raw` on the document node. It has no transaction-time field. |
| Akoma Ntoso | The charter summary says the graph is built to ELI and Akoma Ntoso. | The parser emits canonical Lovdata ELI URLs and JSON. It does not emit Akoma Ntoso. |
| Charter PDF | Same rule: the owner's proposal to Digdir, not a Digdir publication. | No disagreement. |

## Changes from draft v0.1

Each item is a place the draft and the code disagree. The text above is what the code does.

1. **PR #2 has merged.** The draft says the builder track is on PR #2, branch `cursor/phase1-law-graph-agent-f3d1`. The PR #2 merge is `408e2be`. `8d8e547` is the later merge of PR #24. Schema on main is **1.3.0** since PR #34 merged, not 1.1.0.
2. **Relative ELI is no longer accepted.** The draft says that at PR #2 round 6 (`36eb6bc`) law nodes still carry `/eli/lov/…` and that consumers must accept both forms until PR #2 lands. main normalises to `https://lovdata.no/eli/…` and `validate.py` rejects a relative ELI. The HOL fixture confirms this.
3. **Forskrift node id is `forskrift:{lov_id}` (draft form).** An earlier PR #26 head briefly used `law:{lov_id}` with `type: forskrift` and a corpus collision remap. main (PR #34) emits `forskrift:{lov_id}`, optional `dokid` from `dd.dokid`, and has no remap. `sf-…` remains a detection hint, not the id.
4. **Forskrift ELI agrees with the draft.** `https://lovdata.no/eli/forskrift/YYYY/MM/DD/N`. Listed here so the id change in item 3 is not read as an ELI change.
5. **The draft's identifier table omits chapter, condition, reference, and edge ids.** main emits all four. Forms and examples are in section 2.
6. **Section ids match the draft's example** (`section:2011-06-24-30:kapittel-1-paragraf-1`, number `1-1`). The schema string `section:{law_id}:{number}` does not mean the `number` field. The emitted segment is the HTML id.
7. **Unresolved targets are `reference:{slug}`, not `legalref:{normalised citation}`.** The slug can come from citation text that is a short name. Document and section ids are still not derived from titles.
8. **Service record id is `service:{source}:{local}`, not the service URI.** The URI is kept on `uri`. The form is provisional. The draft example `https://platform.altinn.no/resourceRegistry/app_nfk_helse-omsorg` was not in the PR #21 fixtures. The fixture URI checked here is `…/resourceRegistry/ssb-vedtak` → `service:altinn:ssb-vedtak`.
9. **Service legal-link ids are a 20-hex sha256 under `link:`, and the type is `service_legal_link`.** The draft's `link:{type}:{from}:{to}` and the names `HAR_LOVHJEMMEL`, `FINANSIERES_AV`, `OVERFOERES_TIL`, `MAALES_AV`, `GJELDER_GRUPPE`, `I_REGION`, and `TILHOERER_NIVAA` are not emitted by the connector. Since PR #35, `ogl_ontology.links` emits `HAR_LOVHJEMMEL` for asserted links as a separate record with a hashed `link:` id (section 4); the other names are still not emitted.
10. **The connector does not normalise every Lovdata URL to a computed ELI, does not store `source_ref`, and does not set `target_granularity`.** It looks up `target_eli` from the current-laws pack for laws, keeps `target_url` and `section_raw`, and sets `granularity`. Regulations get no `target_eli`. Section anchors are not resolved to law-graph section ids.
11. **Provenance is nested, and the spelling is `licence`.** Required keys are `source`, `source_url`, `source_uri`, `retrieved_at`, `query_sha256`. Also stored: `licence`, `licence_verified`, `attribution`. The draft's flat `license`, `source_ref`, `source_sha256`, `valid_from`, `valid_to`, and `valid_from_raw` on every node, edge, and link are not emitted. Law nodes use `date_in_force_raw`, not `valid_from_raw`, and only on the document node.
12. **Catalogue licence emitted is `CC0-1.0`, not the draft's NLOD 2.0 or CC BY 4.0.** The draft example is `"license": "NLOD 2.0"`, and it treats FDK as NLOD 2.0 and PTV as CC BY 4.0. Main emits `CC0-1.0` for both, with `licence_verified` false until Digdir and DVV confirm in writing. Section 6 has the pages and the file locations.
13. **Manifest path and fields.** The draft says `data/manifests/<source>.json`. PR #21 writes `data/derived/services/{prefix}_services.manifest.json`, including `shacl_shapes_sha256` and `cpsv_ap_no_version` on the FDK run.
14. **Connector package.** The draft lists `core/connectors/fdk_services/` and separate Altinn, DFØ, SSB, and Stortinget packages (DFØ, SSB and Stortinget now exist as `dfo_statsregnskap`, `ssb_pxweb` and `stortinget`; `regjeringen` was added for issue #56). The code is `core/connectors/public_services/` with FDK and Finland PTV, on main since PR #21 merged. PTV is not in the draft's source list. `core/ontology/` holds the `ogl_ontology` package (ids and links) and no SHACL shapes.
15. **JSONL lines are not sorted by `id`.** Keys inside each object are sorted. Line order follows the subject URI.
16. **The `.ttl` file is N-Triples.** The draft asks for Turtle.
17. **Organisation.** The URI pattern in the draft matches the fixture host. The connector does not emit an organisation node. The checked orgnr is `974760673`, not the draft's `922092648`.
18. **Budget, KOSTRA, SSB, and region id rows have no emitter.** They stay provisional. SSB table 14746 is named in `docs/architecture.md` as a curated-link case. No connector writes `ssb:table:14746`.
19. **`docs/contract/` holds this file.** The draft also puts the backlog and the issue files in that folder. Issues stay on GitHub.
20. **Graph store.** The draft says JSON is the source of truth for the Claude track until PostgreSQL 17 and Oxigraph exist. That matches the repository: those stores are not in the tree. The notes file calls PostgreSQL 17 the store on main. Section 9 is the correction.
