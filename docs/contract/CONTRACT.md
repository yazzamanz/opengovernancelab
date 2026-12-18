---
title: Open Governance Lab shared data contract
type: contract
date: "2026-12-18"
status: proposed
source: "Issue #3 draft v0.1, reconciled on 18 Dec 2026 with main law_graph_agent, merged PR #21, and the open head of PR #26"
related:
  issues: [3]
  prs: [21, 22, 26]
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

Related: issue #3, PR #21, PR #26, PR #22. The front matter uses the mapping from the docs convention on PR #25 (`related.issues` / `related.prs`). `docs/INDEX.md` is not on main at `697c1e6`, so this pull request does not add an index row. When that index is on main, add:

`| [docs/contract/CONTRACT.md](contract/CONTRACT.md) | contract | proposed | 2026-12-18 | issue #3; PRs #21, #22, #26 |`

[`docs/notes/project-knowledge-base.md`](../notes/project-knowledge-base.md) is on main and is not edited here. Where that file and this contract overlap, this contract is the one checked against the code.

Applies to both build tracks:

- **Builder track:** `core/agents/law_graph_agent/` and Lag 1 (Regelverk). PR #2 merged as `408e2be`. The agent on main emits schema **1.2.0**. `8d8e547` is the later merge of PR #24, not of PR #2. Regulations (Phase 1B) are open PR #26, branch `cursor/phase1b-regulations-f3d1`, head `2e751adc`, schema **1.3.0**, not merged.
- **Claude track:** connectors and layers outside Lag 1. The public-service connector from PR #21 is on main (`7943987`, merge of `785f8c58`). Package path: `core/connectors/public_services/`.

`Lovgraf_Norge_Digdir_Strategi.pdf` is the owner's **proposal to Digdir**, not a Digdir publication. See [`Lovgraf_Norge_Digdir_Strategi.NOTE.md`](../../Lovgraf_Norge_Digdir_Strategi.NOTE.md). It sets the intent and the minimum bar. A track may go beyond it only when an experiment on real data shows the change is better. No track may deliver anything weaker than the proposal.

Checked on 18 December 2026 against:

- main `697c1e6538ee1a83a705b37e93a6146ce54e8f65` (PR #22 merged on top of `7943987`). PR #22 changes docs only. The connector and `law_graph_agent` lines cited below are unchanged from `7943987`.
- A parse of `fixtures/nlod_hol_excerpt.xml` and `core/connectors/public_services/` (`model.py`, `sources/fdk.py`, `sources/ptv.py`, `conformance.py`, `data/derived/services/fdk_services.manifest.json`)
- PR #26 `parser.py`, `schema.yaml`, `validate.py`, `tests/test_regulations_pack.py`, and `benchmarks/build_corpus_graph.py`

`docs/INDEX.md` is still absent on `697c1e6`, so this revision does not add an index row.

## Rules that stay in force

1. **Claude-track agents never edit `core/agents/law_graph_agent/`.** A change there is an issue for the builder.
2. **`law_graph_agent` stays structure-only.** Statutory structure, conditions, and references. No policy interpretation, no optimisation, no summary. See [`mission.md`](../../core/agents/law_graph_agent/mission.md). The parser on main does not call a model.
3. **Links a source asserts stay separate from suggested links.** A suggested link carries `method`, `confidence`, `evidence`, and `review_status`. It is never presented as a fact.
4. **Stable ids are never derived from titles.** Law and forskrift ids come from the Lovdata date-number. Section ids come from the HTML anchor. Service record ids come from the source key and the source identifier, not the title.
5. **ELI is the canonical legal identifier:** `https://lovdata.no/eli/{lov|forskrift}/YYYY/MM/DD/N`. The graph node id is a separate join key (`law:{lov_id}`).
6. **One builder per branch.** The **builder** is the one agent that creates the branch. That same agent is the **pushing agent**: the only agent that pushes commits to the branch. Every other agent leaves review comments and does not push. New work goes on a new branch. CI does not check this. It is a working rule for agents.

## 1. Repository layout

| Path | What exists | Status |
| --- | --- | --- |
| `core/agents/law_graph_agent/` | Builder track on main. Schema 1.2.0. | Emitted |
| `core/connectors/public_services/` | Sources `fdk.py` and `ptv.py` inside one package. Not `core/connectors/fdk_services/`. | On main (merged PR #21) |
| `core/connectors/altinn_resources/`, `dfo_statsregnskap/`, `ssb_pxweb/`, `ssb_klass/`, `stortinget/` | Not in the repository. | Provisional |
| `core/ontology/` | Not in the repository. Cross-layer link types below are proposed for this folder. Changes need review from both tracks. | Provisional |
| `data/raw/<source>/<YYYY-MM-DD>/` | Not the path PR #21 uses. Raw downloads are not committed. | Provisional |
| `data/derived/services/` | The connector writes `{prefix}_services.jsonl`, `{prefix}_legal_links.jsonl`, `{prefix}_services.ttl`, and `{prefix}_services.manifest.json`. The committed manifest is `fdk_services.manifest.json`. The generated JSONL and N-Triples are not in git. | On main (merged PR #21) |
| `data/manifests/<source>.json` | Not created. Checksums live in the derived-services manifest. | Draft path, unused |
| `data/curated/` | Not in the repository. | Provisional |
| `data/derived/<layer>/` for budget, KOSTRA, SSB | No connector emits these. | Provisional |
| `docs/contract/` | This file. Issues stay on GitHub. | This PR |
| `docs/notes/project-knowledge-base.md` | Reference notes from PR #24. Not a second contract. | On main; not edited here |

Files over 5 MB and anything with personal data stay out of git.

## 2. Identifiers

Ids are stable strings. Never renumber. Never derive an id from a title.

Rows marked **emitted** were read from the code named in the source column. Rows marked **provisional** have no emitter in main, PR #21, or PR #26.

| Entity | ID form the code emits, or the proposed form | Source | Example |
| --- | --- | --- | --- |
| Law (lov) | **Emitted.** Node id `law:{lov_id}` with `lov_id` = `YYYY-MM-DD-N`. Canonical ELI on the node. | main `parser.py`, schema 1.2.0 | `law:2011-06-24-30`, `https://lovdata.no/eli/lov/2011/06/24/30` |
| Regulation (forskrift) | **Emitted by PR #26, not merged.** Same node id `law:{lov_id}`, `type: forskrift`, `lov_id` = `YYYY-MM-DD-N`. ELI `https://lovdata.no/eli/forskrift/YYYY/MM/DD/N`. A `sf-YYYYMMDD-N` filename is only a hint that the document is a forskrift. It is not stored as the id. | PR #26 `parse_law_html`; test asserts `id` starts with `law:` | ELI `https://lovdata.no/eli/forskrift/2011/12/16/1256` with node id `law:2011-12-16-1256` |
| Regulation id prefix `forskrift:` | **Provisional.** Not the parser's id. The benchmark corpus builder rewrites `law:{id}` to `forskrift:{id}` only when that date-number collides with a gjeldende lov. A hand-written SHACL fixture uses `forskrift:2011-12-16-1256`; the schema pattern for a forskrift node is `^law:[^:]+$`, so that fixture id would fail `validate.py`. | PR #26 `build_corpus_graph.py`, `validate.py` | Collision remap only |
| Chapter | **Emitted.** NLOD markup uses `chapter:{lov_id}:{element_id}` from the chapter element's id. The legacy parser has no element id: it uses `chapter:{lov_id}:{number}` from the heading, or `chapter:{lov_id}:0` when a section appears before any chapter. | main `parser.py` (NLOD path and legacy path at the `chapter:{lov_id}:{number}` / `:0` fallbacks), HOL fixture | `chapter:2011-06-24-30:kapittel-1` |
| Section (paragraf) | **Emitted.** `section:{lov_id}:{html_id}` from the article id. The `number` field is separate (`1-1`). Do not invent section ids; look them up. Schema `id_conventions` writes `section:{law_id}:{number}`; that `{number}` token is not the `number` field. | main `_article_section_id`, HOL fixture | `section:2011-06-24-30:kapittel-1-paragraf-1` (number `1-1`) |
| Ledd | **Emitted.** `paragraph:{section_id}:{ordinal}`. `kind` is `ledd`, or `ledd:{label}` / a list kind when the block is a list item. | main parser, HOL fixture | `paragraph:section:2011-06-24-30:kapittel-1-paragraf-1:1` |
| Condition | **Emitted.** `condition:{parent_id}:{ordinal}`. | main parser | `condition:section:2011-06-24-30:kapittel-3-paragraf-6:1` |
| Unresolved legal target | **Emitted.** A `reference` node `reference:{slug(citation)}`, with `resolved: false`, plus `href`, `target_law`, `target_section` when the citation has them. There is no `legalref:` prefix. The slug is taken from the citation string. A citation can be a short name (`Helsepersonelloven`). That is the reference id, not a document id minted from the law's title field. | main `get_or_create_reference` | `reference:ss-12-7` for href `lov/2011-06-24-30/§12-7` |
| Law-graph edge | **Emitted.** `edge:{TYPE}:{from}:{to}:{ordinal}`. | main `GraphBuilder.add_edge` | `edge:CONTAINS:law:2011-06-24-30:chapter:2011-06-24-30:kapittel-1:1` |
| Public service | **Provisional record id, emitted by PR #21.** `service:{source}:{local}`. The published URI stays on `uri` and is the authoritative source key. `local` is `dct:identifier` when that value is not itself a URL, otherwise the last path segment. Host map: `platform.altinn.no` → `altinn`, `data.brreg.no` → `brreg`, otherwise the profile key (`fdk`, `ptv`). The connector comment says this id is provisional until this contract exists. This contract records the emitted form and leaves it provisional. | PR #21 `service_id` | `service:altinn:ssb-vedtak` for `https://platform.altinn.no/resourceRegistry/ssb-vedtak`; `service:brreg:103` |
| Service legal link | **Emitted by PR #21.** `link:` plus the first 20 hex characters of sha256(service id, target URL, pattern, rule URI, legal-resource URI). `type` is `service_legal_link`, not `HAR_LOVHJEMMEL`. | PR #21 `legal_link_id` | `link:` + 20 hex digits (25 characters) |
| Organisation | **Emitted as a field on the service, not as its own node.** `competent_authority[].uri` is the source URI. `id` is the 9-digit orgnr when the URI matches `/organizations/(\d{9})$`, with `id_scheme: no-orgnr`. | PR #21 `fdk.py`, test fixture | `974760673`, `https://organization-catalogue.fellesdatakatalog.digdir.no/organizations/974760673` |
| State budget line, hierarchy, KOSTRA line, KOSTRA function, SSB table / variable / value, region, cross-layer `link:{type}:{from}:{to}` | No emitter. | Draft only | Provisional. Do not treat the draft examples as output. |

**ELI on the law graph.** main normalises any header ELI to `https://lovdata.no/eli/…`. The HOL fixture header is `/eli/lov/2011/06/24/30`; the node `eli` is `https://lovdata.no/eli/lov/2011/06/24/30`. `validate.py` rejects a relative ELI. PR #2 is merged, so consumers of main read the canonical form only. PR #26 does the same for forskrift (`https://lovdata.no/eli/forskrift/…`) and its SHACL shapes reject a relative or dokument-URL ELI.

**ELI on a service legal link (merged PR #21).** `parse_lovdata_url` does not rewrite a date into an ELI. For a law, `target_eli` is the ELI stored in the pinned current-laws pack, or null when the law is not in that pack. The connector comment says Lovdata ELIs are not a fixed rewrite of the law id. A forskrift URL does not get a `target_eli`. The original URL is `target_url`. A `§` fragment is `section_raw`. `granularity` is `section`, `law`, `regulation`, or `unparsed`. There is no `source_ref` and no `target_granularity`. `law_graph_id` is `law:{doc_id}` for laws only. The connector does not look the section up in the law graph.

`target_in_current_law` is `parsed.in_current_laws`: true or false for a law, null for a regulation or an unparsed URL. false means the law is not in the pinned current-laws pack (missing or repealed).

## 3. File formats

**Law graph (emitted on main).** `{ "meta", "nodes", "edges" }`. `meta` requires `schema_version`, `source`, `agent`. On main, `schema_version` is `1.2.0`. PR #26 sets `1.3.0` and adds node type `forskrift`. The draft's "schema 1.1.0" is not what either tree emits.

**Service records (PR #21).** JSON Lines, UTF-8, one record per line. Keys inside each object are sorted. Lines follow sorted subject-URI order, not sorted `id`. The file named `{prefix}_services.ttl` is N-Triples, not Turtle.

**Service manifest (merged PR #21).** `{prefix}_services.manifest.json` next to those files. It is the validation report plus `retrieved_at`, `source_url`, `connector_version`, `query_sha256`, `triple_count`, `licence` (object with `claimed`, `verified`, `evidence`, `attribution`), and `outputs` (per file `sha256` and `bytes`). The FDK run also writes `shacl_shapes_sha256` (`4ea9b04099c73ecffe0adde1cb9a810c39ea97306641e12d8621a25efdfa9172`) and `cpsv_ap_no_version` (`1.2.0`). `legal_links_target_not_in_current_law` counts links whose `target_in_current_law` is false. The committed FDK manifest records **14**.

**Curated links.** The draft CSV header is not implemented. Provisional.

**Numbers.** No DFØ connector exists. The draft rule (NOK with `.` in JSON; DFØ CSV is ISO-8859-1, `;`-separated, `,` decimals) stays provisional.

**Graph store.** main writes JSON. There is no PostgreSQL or Oxigraph package in the repository. [`docs/architecture.md`](../architecture.md) plans PostgreSQL 17 as a bitemporal store and Oxigraph as the RDF projection, and says the benchmark scripts are not in the repo yet. PR #26 (not merged) adds that benchmark and keeps the same store choice. Until that store is in the repository, JSON remains the artifact the code produces. The Claude track does not treat a planned database as the source of truth.

## 4. Cross-layer link types

Vedlegg A of the proposal defines the legal relations the law graph already emits: `HJEMLER`, `HENVISER_TIL`, `TOLKER`, `FORARBEIDER_TIL`, `IMPLEMENTERER`, `ENDRER`, `OPPHEVER`, plus `CONTAINS`. Those edges have optional `evidence`. They do not carry `method`, `confidence`, or `review_status`. They are structure from the text, not suggested links. Directions on main (schema 1.2.0):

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

PR #26 allows a forskrift node as an endpoint of the same relations. It does not change those type names. That change is not on main.

Proposed cross-layer types (`HAR_LOVHJEMMEL`, `FINANSIERES_AV`, `OVERFOERES_TIL`, `MAALES_AV`, `GJELDER_GRUPPE`, `I_REGION`, `TILHOERER_NIVAA`) are **not emitted**. They belong in `core/ontology/` when that folder exists, and they do not change the law-graph schema without builder agreement.

What PR #21 emits instead, for legal links the catalogue states:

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

The connector copies source facts only. It does not infer, suggest, or fill gaps. A suggested lovhjemmel, if a later branch adds one, is a different record and must carry `method`, `confidence` (0–1), `evidence`, and `review_status` (`unreviewed`, `accepted`, `rejected`). Suggested links are never presented as facts.

## 5. Provenance and validity

The draft's single flat object is not what the code writes. Record the shape below.

**Service and service-legal-link (PR #21).** Nested `provenance`:

```json
{
  "source": "fdk",
  "source_url": "https://sparql.fellesdatakatalog.digdir.no",
  "source_uri": "https://platform.altinn.no/resourceRegistry/ssb-vedtak",
  "retrieved_at": "2026-12-18T12:00:00Z",
  "query_sha256": "...",
  "licence": "NLOD-2.0",
  "licence_verified": false,
  "attribution": "Digitaliseringsdirektoratet, Felles datakatalog (data.norge.no)"
}
```

`validate` requires `source`, `source_url`, `source_uri`, `retrieved_at`, and `query_sha256`. The key is `licence`, not `license`. There is no `source_ref`, `source_sha256`, `valid_from`, `valid_to`, or `valid_from_raw` on these records. The snapshot checksum of a generated file is `outputs.<name>.sha256` on the manifest. The JSON above is what PR #21 writes today (`NLOD-2.0` for FDK, `CC-BY-4.0` for PTV, `licence_verified` false). The licence this contract expects for both catalogues is `CC0-1.0` (section 6). An unknown source leaves `licence` null rather than guessing.

**Law and forskrift nodes.** Top-level fields, not a provenance object. `valid_from` and `valid_to` are null or `YYYY-MM-DD`. `date_in_force_raw` keeps the header text verbatim (the draft's `valid_from_raw` name is not used). A multi-date or prose header, including "Kongen bestemmer", leaves `valid_from` null. Those dates are not copied onto sections or edges. HOL fixture: `date_in_force_raw` is `2012-01-01, 2012-07-01, 2014-04-01, 2016-01-01`, and `valid_from` is null. `meta.input_sha256` is the hash of the input document. There is no transaction-time column in schema 1.2.0.

Dates come only from the source and are never guessed. Unknown stays null.

## 6. Licences

**Normative for readers of data this repository emits today.** FDK records `licence` `NLOD-2.0`. PTV records `licence` `CC-BY-4.0`. Both set `licence_verified` to false. Read those strings as what the files contain. Do not treat them as a confirmed publisher licence.

**Target, pending confirmation.** `CC0-1.0` for both catalogues, with `licence_verified` still false until Digdir and DVV confirm in writing (requested). This pull request does not change the connector. A separate pull request will change the emitted strings. This is the catalogue licence for records the connector copies. It is not a decision to republish the law graph.

Checked 18 December 2026:

- **FDK.** [Tjenestebeskrivelser på data.norge.no](https://data.norge.no/nb/datasets/1c1bea60-90de-3f52-9b2f-0329386a1013) states **Lisens: Creative Commons CC0 1.0 Universal**. Its RDF `dct:license` is [`http://publications.europa.eu/resource/authority/licence/CC0`](http://publications.europa.eu/resource/authority/licence/CC0). That dataset is part of [Felles datakatalog](https://data.norge.no/nb/datasets/134eae07-31bb-3449-8c58-55c8829bd787). The parent dataset's distribution says **Lisens: Ikke oppgitt**, and its RDF has no `dct:license`. The service-description dataset is the one that states the licence. PR #21's evidence URL is the parent page, which is why that pull request read the licence as missing.
- **PTV.** [Suomi.fi Finnish Service Catalogue](https://avoindata.fi/data/en/dataset/palvelutietovaranto) states a CC0 waiver ("has waived all copyright and related or neighboring rights"). The PTV terms of use dated 3.9.2026, section 7 (*Palvelun omistus- ja muut immateriaalioikeudet*), say the published data "annetaan jatkohyödynnettäviksi CC0-lisenssillä". The terms PDF is [Käyttöehdot, 3.9.2026](https://cdn.verkkopalvelu.suomi.fi/files/Kayttoehdot_Suomi.fi_palvelutietovaranto_2026_julkaistava_versio-5e0ae55ade279e9918960fc3b2d137f3.pdf), linked from the [terms page](https://kehittajille.suomi.fi/palvelut/palvelutietovaranto/palvelutietovarannon-kayttoonotto/kayttoehdot).

The strings above are what main `7943987` writes (the same lines as PR #21 head `785f8c58`). This pull request does not change that code:

| Place | What it records |
| --- | --- |
| `core/connectors/public_services/public_services/sources/fdk.py:106` | `licence_claimed="NLOD-2.0"` |
| `core/connectors/public_services/public_services/sources/ptv.py:61` | `licence_claimed="CC-BY-4.0"` |
| `core/connectors/public_services/tests/test_ptv.py:70` | asserts `provenance.licence == "CC-BY-4.0"` |
| `core/connectors/public_services/README.md` licence table | FDK "NLOD 2.0 (claimed)", PTV "CC BY 4.0 (claimed)" |
| `docs/lab/public-services-lab-2026-12-18.md` | records carry NLOD 2.0 for Norway and CC BY 4.0 for PTV, `licence_verified: false` |

[Issue #29](https://github.com/yazzamanz/opengovernancelab/issues/29) tracks the connector change that sets both emitted values to `CC0-1.0` once Digdir and DVV confirm in writing. That change is a separate pull request. The PTV terms also reserve DVV's right to change the open-data licence. Until the connector changes, readers see `NLOD-2.0` and `CC-BY-4.0` with `licence_verified: false`.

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
| Graph store | Says PostgreSQL 17 is the store on main, preliminary pending a benchmark rerun. | main emits JSON. No PostgreSQL or Oxigraph code is in the repository. `docs/architecture.md` plans that store and says the benchmark scripts are not in the repo. PR #26 (not merged) contains the benchmark. |
| SHACL in CI | Says pyshacl is the CI and publication gate. | main CI runs pytest and the in-parser `schema.yaml` validator. The pyshacl gate is on PR #26, not on main. |
| LLM | Says an LLM is used only for hard cases. | `law_graph_agent` does not call a model. It is structure-only. A residual LLM is a plan in `docs/architecture.md`, and vLLM is listed there as not yet exercised. |
| Suggested lovhjemler | The architecture note, which the notes point at, proposes suggesting lovhjemler for unlinked services. | PR #21 emits only links the source asserts (`asserted_by: source`). Suggested links are not written. |
| Transaction time | Says the temporal model on main is dual-track, transaction time and valid time. | Schema 1.2.0 has `valid_from`, `valid_to`, and `date_in_force_raw` on the document node. It has no transaction-time field. |
| Akoma Ntoso | The charter summary says the graph is built to ELI and Akoma Ntoso. | The parser emits canonical Lovdata ELI URLs and JSON. It does not emit Akoma Ntoso. |
| Charter PDF | Same rule: the owner's proposal to Digdir, not a Digdir publication. | No disagreement. |

## Changes from draft v0.1

Each item is a place the draft and the code disagree. The text above is what the code does.

1. **PR #2 has merged.** The draft says the builder track is on PR #2, branch `cursor/phase1-law-graph-agent-f3d1`. The PR #2 merge is `408e2be`. `8d8e547` is the later merge of PR #24. Schema on main is **1.2.0**, not 1.1.0. PR #26, unmerged, is **1.3.0**.
2. **Relative ELI is no longer accepted.** The draft says that at PR #2 round 6 (`36eb6bc`) law nodes still carry `/eli/lov/…` and that consumers must accept both forms until PR #2 lands. main normalises to `https://lovdata.no/eli/…` and `validate.py` rejects a relative ELI. The HOL fixture confirms this.
3. **Forskrift node id is `law:{lov_id}` with `type: forskrift`.** The draft says `forskrift:{forskrift_id}` and Lovdata dokid `sf-…`. PR #26's parser and its regulations test use `law:`. `sf-…` is a detection hint, not the id. `forskrift:{id}` appears only in the benchmark collision remap and in a hand-written SHACL fixture that does not match the schema id pattern. That prefix is provisional.
4. **Forskrift ELI agrees with the draft.** `https://lovdata.no/eli/forskrift/YYYY/MM/DD/N`. Listed here so the id change in item 3 is not read as an ELI change.
5. **The draft's identifier table omits chapter, condition, reference, and edge ids.** main emits all four. Forms and examples are in section 2.
6. **Section ids match the draft's example** (`section:2011-06-24-30:kapittel-1-paragraf-1`, number `1-1`). The schema string `section:{law_id}:{number}` does not mean the `number` field. The emitted segment is the HTML id.
7. **Unresolved targets are `reference:{slug}`, not `legalref:{normalised citation}`.** The slug can come from citation text that is a short name. Document and section ids are still not derived from titles.
8. **Service record id is `service:{source}:{local}`, not the service URI.** The URI is kept on `uri`. The form is provisional. The draft example `https://platform.altinn.no/resourceRegistry/app_nfk_helse-omsorg` was not in the PR #21 fixtures. The fixture URI checked here is `…/resourceRegistry/ssb-vedtak` → `service:altinn:ssb-vedtak`.
9. **Service legal-link ids are a 20-hex sha256 under `link:`, and the type is `service_legal_link`.** The draft's `link:{type}:{from}:{to}` and the names `HAR_LOVHJEMMEL`, `FINANSIERES_AV`, `OVERFOERES_TIL`, `MAALES_AV`, `GJELDER_GRUPPE`, `I_REGION`, and `TILHOERER_NIVAA` are not emitted.
10. **The connector does not normalise every Lovdata URL to a computed ELI, does not store `source_ref`, and does not set `target_granularity`.** It looks up `target_eli` from the current-laws pack for laws, keeps `target_url` and `section_raw`, and sets `granularity`. Regulations get no `target_eli`. Section anchors are not resolved to law-graph section ids.
11. **Provenance is nested, and the spelling is `licence`.** Required keys are `source`, `source_url`, `source_uri`, `retrieved_at`, `query_sha256`. Also stored: `licence`, `licence_verified`, `attribution`. The draft's flat `license`, `source_ref`, `source_sha256`, `valid_from`, `valid_to`, and `valid_from_raw` on every node, edge, and link are not emitted. Law nodes use `date_in_force_raw`, not `valid_from_raw`, and only on the document node.
12. **Catalogue licence is `CC0-1.0`, not the draft's NLOD 2.0 or CC BY 4.0.** The draft example is `"license": "NLOD 2.0"`, and it treats FDK as NLOD 2.0 and PTV as CC BY 4.0. The FDK service-description dataset and the PTV terms of use (3.9.2026, section 7) both state CC0 1.0. Section 6 has the pages. PR #21 still records `NLOD-2.0` and `CC-BY-4.0` at `fdk.py:106`, `ptv.py:61`, `test_ptv.py:70`, the README licence table, and `docs/lab/public-services-lab-2026-12-18.md`. `licence_verified` is false, pending written confirmation from Digdir / DVV (requested). This pull request does not change the connector. [Issue #29](https://github.com/yazzamanz/opengovernancelab/issues/29) tracks the follow-up that corrects those strings once that confirmation is in.
13. **Manifest path and fields.** The draft says `data/manifests/<source>.json`. PR #21 writes `data/derived/services/{prefix}_services.manifest.json`, including `shacl_shapes_sha256` and `cpsv_ap_no_version` on the FDK run.
14. **Connector package.** The draft lists `core/connectors/fdk_services/` and separate Altinn, DFØ, SSB, and Stortinget packages. The code is `core/connectors/public_services/` with FDK and Finland PTV, on main since PR #21 merged. PTV is not in the draft's source list. `core/ontology/` has a stub README and no shapes.
15. **JSONL lines are not sorted by `id`.** Keys inside each object are sorted. Line order follows the subject URI.
16. **The `.ttl` file is N-Triples.** The draft asks for Turtle.
17. **Organisation.** The URI pattern in the draft matches the fixture host. The connector does not emit an organisation node. The checked orgnr is `974760673`, not the draft's `922092648`.
18. **Budget, KOSTRA, SSB, and region id rows have no emitter.** They stay provisional. SSB table 14746 is named in `docs/architecture.md` as a curated-link case. No connector writes `ssb:table:14746`.
19. **`docs/contract/` holds this file.** The draft also puts the backlog and the issue files in that folder. Issues stay on GitHub.
20. **Graph store.** The draft says JSON is the source of truth for the Claude track until PostgreSQL 17 and Oxigraph exist. That matches the repository: those stores are not in the tree. The notes file calls PostgreSQL 17 the store on main. Section 9 is the correction.
