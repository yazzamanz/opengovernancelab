---
title: "Open Governance Lab — Project Notes"
type: notes
date: "2026-12-18"
status: draft
source: "OpenGovernance.ai project export (Claude), 18 Dec 2026"
related:
  prs: [21, 22, 25]
---

# Open Governance Lab — Project Notes

**Forvaltningstvilling (Governance Digital Twin) knowledge base**

> **Compiled:** 2026-12-18
> **Source:** the *OpenGovernance.ai* Claude project. This file holds 14 project documents (Parts 00–13) plus the third-party PDFs indexed in Part 14. An earlier export header said "16 project docs and 9 PDF files". Parts 00–13 are 14 documents, so that project-doc count does not match this file. Part 14 indexes eight distinct third-party PDFs; the policymaking paper was stored twice, which is one way a file count reaches nine.
> **Status:** working notes, not an official publication

---

## About this file

This is a single-file export of everything held in the OpenGovernance.ai project, kept in the repo as reference notes. It is meant to be read top to bottom, or searched.

### Provenance and framing

- **The charter document is a proposal, not a Digdir publication.** Parts 01–11 are derived from `Lovgraf_Norge_Digdir_Strategi.pdf` (April 2026), Jan Eivind Danielsen's **proposal to Digitaliseringsdirektoratet (Digdir)**, prepared as a basis for a pilot decision. It is **not** issued or endorsed by Digdir. See [`Lovgraf_Norge_Digdir_Strategi.NOTE.md`](../../Lovgraf_Norge_Digdir_Strategi.NOTE.md). Where the notes say "DigDir's data center", "DigDir's mandate", "DigDir's project", or "what DigDir is building", or otherwise present the Forvaltningstvilling as Digdir's project or work, read it as the proposal's wording. The material in this file is Jan Eivind Danielsen's proposal and material collected for it.
- **"Architect's notes" are working analysis.** Blocks labelled *Architect's note* or *Architect's notes (for our future work)* are commentary written by an AI assistant while analysing the source material. They are not part of the source document and are not positions of any named organisation.
- **Annotations on external resources may be out of date.** Part 09 was written from knowledge available up to January 2026. Verify before citing in formal documents.
- **Original file names are kept.** The parts below were originally separate files (`00_INDEX.md` … `13_brreg_mandate.md`). Cross-references such as `12_sovereign_digital_platform.md` refer to the matching part in this file (see the table of contents).
- **Third-party documents are summarised, not reproduced.** The PDFs in Part 14 belong to their authors and have their own licences. This file gives short summaries and citations only. Read the originals at the sources given.
- **Private share links are omitted.** Two Google Drive links in the material Jan Eivind Danielsen collected for the proposal (the Sovereign Digital Platform paper and slides) are replaced by a description. That collection is his, not a Digdir issuance or endorsement. The public source given in Part 12 is a SlideShare slide deck, not the paper. No AIS eLibrary record of the paper was found under ECIS 2018.

### Relationship to this repository

Parts 01–11 record the April 2026 charter **proposal**. They are not the current build decisions. Where they disagree with this repository, [`docs/architecture.md`](../architecture.md) on main wins. Blocks below labelled **Current OGL decisions (supersede this section)** mark those spots. The original proposal text is kept underneath.

Current decisions:

- **Graph store.** PostgreSQL 17 is the bitemporal source of truth, with Oxigraph as the RDF/SPARQL projection, instead of Apache AGE. This choice is preliminary, pending the benchmark rerun.
- **Extraction.** The deterministic Lovdata XML extractor comes first (Lovdata's structured links plus citation grammar). An LLM is used only for hard cases.
- **Temporal model.** A dual-track model (transaction time and valid time), with validity on the law node. `gyldig_fra` / `gyldig_til` are not stamped on every object, and dates are not invented.
- **Validation.** pyshacl is the CI and publication SHACL gate. The in-parser Python validator remains the fast parse-loop check.
- **Lag 2.** SSB linking is two-tier: topic-crosswalked retrieval, plus curated links for cross-cutting tables such as 14746.
- **Guardrail.** [`core/agents/law_graph_agent`](../../core/agents/law_graph_agent/) (Phase 1) is strictly structure-only: statutory structure, conditions and references. No interpretation and no optimization. See [`mission.md`](../../core/agents/law_graph_agent/mission.md). Any summarising, simplification or LLM agents — including UC4, chat, and the classification and linking agents in Part 06 — sit above the graph as separate, reviewable layers. They are not part of `law_graph_agent`.

### Table of contents

| Part | Title | Origin |
|------|-------|--------|
| [00](#part-00-knowledge-base-index) | Knowledge base index | Project doc `00_INDEX.md` |
| [01](#part-01-project-summary) | Project summary | `01_project_summary.md` |
| [02](#part-02-legal-framework) | Legal framework | `02_legal_framework.md` |
| [03](#part-03-architecture) | Architecture | `03_architecture.md` |
| [04](#part-04-governance-model) | Governance model | `04_governance_model.md` |
| [05](#part-05-use-cases) | Use cases | `05_use_cases.md` |
| [06](#part-06-pilot-plan) | Pilot plan | `06_pilot_plan.md` |
| [07](#part-07-recommendations) | Recommendations | `07_recommendations.md` |
| [08](#part-08-international-landscape) | International landscape | `08_international_landscape.md` |
| [09](#part-09-external-resources) | External resources | `09_external_resources.md` |
| [10](#part-10-glossary-and-standards) | Glossary and standards | `10_glossary_and_standards.md` |
| [11](#part-11-open-questions) | Open questions | `11_open_questions.md` |
| [12](#part-12-sovereign-digital-platform) | Sovereign Digital Platform | `12_sovereign_digital_platform.md` |
| [13](#part-13-brønnøysundregistrene-mandate) | Brønnøysundregistrene mandate | `13_brreg_mandate.md` |
| [14](#part-14-reference-library-and-project-files) | Reference library and project files | Project files, link list, and the Teknologirådet doc |

### The Open Governance Lab in brief

Open Governance Lab is an open-source, AI-driven, human-in-the-loop policy stack. It connects official data (statistics and laws), runs transparent simulations, checks legal and equity constraints, and provides an open UI for proposals, evidence and critique. It closes the loop through **Outcome Accounts** and **Decision Records**. It can be deployed anywhere: inject laws and regulations, hook up your statistics, and run governance.

**The agentic core.** Every capability — ingesting laws, building ontologies, running simulations, proposing improvements, evolving the UI, managing infrastructure — is implemented as an agent or a composition of agents. That makes integration a permanent capability rather than a one-time project. Humans provide intent, constraints and values. Agents execute, integrate, simulate and explain.

---
## Part 00: Knowledge base index

*Original file: `00_INDEX.md`*

**Norsk Forvaltningstvilling — Knowledge Base Index**

**Purpose:** Structured knowledge base for the "Forvaltningstvilling" (Governance Digital Twin) project proposed to Digdir. Built from Jan Eivind Danielsen's proposal and material collected for it (April 2026). Not a Digdir project; not issued or endorsed by Digdir.

**Historical — original Claude-project instructions (not for this repository):**
The lines below are how the export told people to reuse these files inside that Claude project. They are not instructions for this repo.

Upload these files to Project Files. When asking questions, Claude will retrieve relevant context. Each file is self-contained and tagged with topic keywords in the frontmatter for discoverability.

### File map

| # | File | Topic | When to reference |
|---|------|-------|-------------------|
| 00 | `00_INDEX.md` | This file | Always — orientation |
| 01 | `01_project_summary.md` | Vision, 5-layer model, why-DigDir | Strategy, stakeholder framing, exec briefings |
| 02 | `02_legal_framework.md` | Åndsverkloven §14, HR-2019-1725-A (Lovdata), GDPR | Any data sourcing, IP, compliance question |
| 03 | `03_architecture.md` | 4-layer technical stack, components, licenses | Technical design, build/buy, vendor talks |
| 04 | `04_governance_model.md` | Open core + certification + governance | Operating model, sustainability, control questions |
| 05 | `05_use_cases.md` | The 5 value examples (UC1–UC5) | Prioritization, pilot scoping, ROI framing |
| 06 | `06_pilot_plan.md` | 12-month phases, team, infrastructure, costs | Planning, budget, resourcing, timeline |
| 07 | `07_recommendations.md` | The 10 strategic recommendations | Decision points, kickoff, risk mitigation |
| 08 | `08_international_landscape.md` | Open Governance Lab + Norway's contribution | Partnerships, positioning, ecosystem |
| 09 | `09_external_resources.md` | Annotated links collected for the proposal (Jan Eivind Danielsen; not issued or endorsed by Digdir) | Reference lookups, source verification |
| 10 | `10_glossary_and_standards.md` | ELI, SKOS-AP-NO, CPSV-AP-NO, Akoma Ntoso, etc. | Standards questions, semantic interop |
| 11 | `11_open_questions.md` | Gaps, risks, things to validate | Project planning, due diligence |
| 12 | `12_sovereign_digital_platform.md` | Bygstad & D'Silva (2018) SDP framework + Altinn lessons | **Conceptual anchor** — exec briefings, framing, Nordic angle, historical context |
| 13 | `13_brreg_mandate.md` | NFD's formal instruction to BRREG (2020) | UC5 partnership formalization, sikkerhetsloven, agency mandate |

### Quick context for any new conversation

The Forvaltningstvilling is a **digital twin of Norwegian governance**, built as a knowledge graph that connects:

1. **Regulation** (laws, regulations, court rulings, preparatory works)
2. **Consequence** (statistics from SSB)
3. **Services** (public service catalog via CPSV-AP-NO)
4. **Casework** (future — case management systems)
5. **Budget** (future — state budget data)

**Conceptual framing (per Bygstad & D'Silva, 2018):** The Forvaltningstvilling is a new **authoritative register** added to Norway's existing **Sovereign Digital Platform** (Altinn + national registers). It is not a stand-alone tool; it is register-class infrastructure. See `12_sovereign_digital_platform.md`.

**Built on:** open source, locally hosted (Norwegian data center, no cloud lock-in), agentic AI for graph construction. **Anchored by:** existing DigDir standards (SKOS-AP-NO, CPSV-AP-NO, DCAT-AP-NO) and data.norge.no.

**Critical legal anchor:** HR-2019-1725-A (Supreme Court). The graph MUST be built from primary sources — never scraped from Lovdata's database.

**Pilot scope being decided:** 12-month full-scale pilot covering layers 1–2 and preparing layer 3.

---

## Part 01: Project summary

*Original file: `01_project_summary.md`. Topic keywords: forvaltningstvilling, digital twin, vision, layers, mandate, digdir. Source: `Lovgraf_Norge_Digdir_Strategi.pdf` (April 2026), section 1.*

**01 — Project Summary: The Norwegian Governance Digital Twin**

### The problem in one sentence

Norwegian law is invisible to machines. As of March 2019: 3,217 central regulations, 9,435 local regulations, 736 laws, hundreds of thousands of court rulings, 50+ years of preparatory works — all isolated documents with no machine-readable links between them. Meanwhile statistics live in SSB, municipal economy in KOSTRA, casework in domain systems, budgets in the state accounts — separate silos with no shared structure.

**Result:** No one in Norwegian public administration can answer holistically: *"If we change this provision, which municipalities are affected, how many citizens, what does it cost, and which services need updating?"*

### The vision: a 5-layer digital twin

The Forvaltningstvilling is built layer by layer. Each layer adds value on top of the previous one. The pilot covers layers 1–2 and prepares for layer 3.

| Layer | Content | Status in pilot |
|-------|---------|-----------------|
| **1 — Regulation** | Laws, regulations, preparatory works, court rulings as a machine-readable knowledge graph with temporal versioning. Connected to EU/EEA law via the ELI standard. | **In scope** (months 1–6) |
| **2 — Consequence** | SSB Statistics Bank linked to the law graph. See not just what changes, but who and how many are affected — population, business, geography, economy. | **In scope** (months 7–9) |

> **Editor's note (charter inconsistency):** This table puts Lag 2 (SSB / consequence) in months 7–9. The pilot phase table in Part 06 puts months 7–9 on EEA linking (phase 3), not on SSB. Both figures come from the charter. They are not reconciled here.
| **3 — Services** | Public services linked to their legal basis via CPSV-AP-NO. When a law changes, services that need updating are auto-flagged. | **Prepared** (months 10–12, UC5) |
| **4 — Casework** | Case management systems connected. Regulatory changes trace from Stortinget all the way to a caseworker's screen. | Future |
| **5 — State budget** | Budget data linked to regulation. Consequence analyses include economic effects: *"This change affects 47 regulations, 357 municipalities, 5.4M citizens, three ministerial domains, and an estimated budget impact of X million NOK."* | Future |

### Why this is a DigDir project (not an IT project)

> **Editor's note:** This heading is the proposal's framing. The Forvaltningstvilling is a project proposed to Digdir. It is not a Digdir project, and it is not issued or endorsed by Digdir.

Three principles make this strategically core to DigDir's mandate:

#### 1. It builds on what already exists

- **SKOS-AP-NO, CPSV-AP-NO, DCAT-AP-NO** — standards DigDir already manages — are the foundation
- **data.norge.no** is the distribution channel
- **Felles datakatalog** is the registration tool
- **Kunnskapsmotoren** from Brønnøysundregistrene has already proven the graph structure works
- *No new platform is being built alongside existing ones — this enriches what already exists*

#### 2. It realizes the government's data policy

- Laws and regulations are among the most-requested public data, but among the worst-available in machine-readable form
- An open Forvaltningstvilling on data.norge.no would be DigDir's most visible delivery of the "data as a resource" vision
- **NOU 2024:14 "Med lov skal data deles"** provides the legal mandate

#### 3. It positions Norway internationally

- **Åndsverkloven § 14** gives one of the world's most liberal regimes for reuse of legal information
- Combined with open source and links to international projects (e.g., Open Governance Lab), Norway can move from adopting EU standards to setting them

### Strategic posture

> *"It's not a new platform. It's an enrichment of what already exists."*

This framing matters for stakeholder management: the project should **never** be sold as "build a new system." It should be sold as **"connect what we already have"** — DigDir's existing standards + existing data catalog + existing demonstrated technology (Kunnskapsmotoren) + existing legal mandate (NOU 2024:14) + existing primary sources (Lovdata API, Stortinget API, Domstoladministrasjonen).

#### A stronger framing: register-class infrastructure, not a tool

Per Bygstad & D'Silva (2018) — see `12_sovereign_digital_platform.md` — Norway already has a **Sovereign Digital Platform** (Altinn + Folkeregisteret + Enhetsregisteret + matrikkel + ID-porten). The Forvaltningstvilling is best understood not as a "legal tech project" but as **a new authoritative register added to the existing SDP fabric**: a machine-readable, certified-current register of Norwegian law and its consequences.

This framing has practical implications:
- **Funding:** register-class infrastructure is funded as long-term institutional capacity, not as project budget
- **Governance:** trust and continuity matter more than feature velocity
- **Stakeholders:** the relevant audience is the SDP custodian community (DigDir, BRREG, Skatteetaten, SSB, DA) — not just legal-tech professionals
- **Comparison:** Altinn took 15 years to mature into what it is. The Forvaltningstvilling is a 12-month pilot of something that, if successful, becomes a similar long arc.

### Why now

Three converging conditions:

1. **Industrial digital twins are mature** — Norway is world-leading in this field
2. **The AI revolution** — agentic AI on open-source LLMs running in own data centers makes complex builds feasible without massive headcount
3. **Cost and risk are now low enough to pilot** — what would have required 15–20 people can be done by a 5-person core team augmented with agents

---

## Part 02: Legal framework

*Original file: `02_legal_framework.md`. Topic keywords: åndsverkloven, copyright, database protection, HR-2019-1725-A, lovdata, GDPR, datadelingsloven, NOU 2024:14. Source: `Lovgraf_Norge_Digdir_Strategi.pdf`, section 2. Criticality: HIGH — gates everything else.*

**02 — Legal Framework**

This is the gating chapter. Get the legal foundation wrong, and the whole project is exposed. Three pillars: copyright (Åndsverkloven §14), database protection (HR-2019-1725-A), and personal data (GDPR).

### 2.1 Åndsverkloven §14 — The main rule (your enabler)

**Åndsverkloven 2018 §14 first paragraph:** Laws, regulations, court rulings, and other decisions of public authority are **without protection** under the Act.

This is broader than many realize:

| Source type | Free use? | Note |
|-------------|-----------|------|
| Laws and regulations | ✅ Yes — fully free, including machine processing | No restrictions |
| Court rulings (judgment text itself) | ✅ Yes — but see §2.3 on database protection | Content is free; Lovdata's compilation is not |
| Preparatory works (NOUs, propositions, recommendations) | ✅ Yes | Issued by public authority or publicly appointed committee |
| Official translations of the above | ✅ Yes | Same regime |

**Important exception:** Works **not** created specifically for use in public documents but cited or attached as appendices are still protected. Poetry, music, and artworks are always protected.

### 2.2 What this means for the law graph — sources you can use freely

| Data source | Basis | Free? | Note |
|-------------|-------|-------|------|
| Current laws | åvl. §14(1) | ✅ Yes | No restriction |
| Regulations | åvl. §14(1) | ✅ Yes | No restriction |
| Supreme Court rulings | åvl. §14(1) | ⚠️ Yes, but… | Database protection may apply (§2.3) |
| Court of Appeal rulings | åvl. §14(1) | ⚠️ Yes, but… | Access via DA |
| District court rulings | åvl. §14(1) | ⚠️ Yes, but… | Limited publication |
| NOUs, Prop., Innst. | åvl. §14(1)–(2) | ✅ Yes | Stortinget API |
| EU directives (EUR-Lex) | EU open access | ✅ Yes | CELLAR/SPARQL |
| Legal academic literature | Copyrighted | ❌ No | Requires agreement |

### 2.3 Database protection — THE biggest legal challenge (HR-2019-1725-A)

Even though court rulings themselves are copyright-free, **collections** of rulings can be protected as databases. Åndsverkloven §24 (formerly §43) gives a special "sui generis" protection to databases where significant investment has been made in collection, verification, and presentation.

#### The Lovdata case (binding precedent)

**HR-2019-1725-A** (11 September 2019) — Supreme Court, unanimous.

- **Parties:** Stiftelsen Lovdata vs. rettspraksis.no
- **Facts:** rettspraksis.no extracted thousands of Supreme Court rulings from Lovdata's databases and republished them for free
- **Holding:** Extraction and online publication of this material violates Lovdata's exclusive right under åvl. §24
- **Remedy:** rettspraksis.no ordered to delete Supreme Court rulings 2003–2007. Lovdata awarded **773,200 NOK** in costs across three instances.
- **Reasoning:** Lovdata invested at least **52 person-years** in building the Supreme Court ruling databases, with total costs in the hundreds of millions of kroner. First-voting Justice Erik Thyness: this is exactly the kind of investment §24 exists to protect.
- **Free speech defense:** Grunnloven §100 + ECHR Art. 10 considered, did not change the result.

#### What this means for DigDir — the operational rule

> The Supreme Court only rejected use of material **extracted from Lovdata's database**. The rulings themselves are still free under åvl. §14 — anyone can fetch them directly from the courts. Database protection protects the **investment in compilation**, not the content of individual rulings.

**Operational consequence:**
- ✅ DigDir CAN build its own legal knowledge graph
- ❌ DigDir CANNOT copy or scrape Lovdata's databases
- ✅ Rulings must come **directly from the courts** — either via Domstoladministrasjonen's case management system **Lovisa** or via a formal data sharing agreement
- ✅ Database protection is not an exclusive right to *make* such systems — it only forbids freeloading on others' investments

**Architectural implication:** The data ingestion pipeline must be built on **primary sources**, not Lovdata's paid database. This shapes the entire data sourcing strategy.

### 2.4 Datadelingsloven and DigDir's mandate

**NOU 2024:14 "Med lov skal data deles"** laid the groundwork for the new data sharing law, implementing the EU Open Data Directive in Norwegian law. The proposal imposes on public bodies a **duty to actively make high-value datasets available in machine-readable formats via APIs**.

Legal data fits this framework. Government data policy: data shall be opened when it can be and shielded when it must be. Datasets shall be accessible, findable, usable, and combinable with other data.

DigDir already manages **data.norge.no** (Felles datakatalog) and is the national resource center for data sharing. **A law graph is a natural extension of this mandate.**

### 2.5 GDPR and personal data

Court rulings can contain sensitive personal information. Even though publication of rulings has a basis in court legislation, the law graph must handle personal data correctly:

- **Anonymization** must occur before data enters the graph
- **NER models** (Named Entity Recognition) can automate anonymization
- **DPIA** (Data Protection Impact Assessment) must be done before pilot start
- **Personvernombud** (Data Protection Officer) must be involved in pipeline design

### 2.6 Recommended legal strategy

1. **Build the law graph from primary sources:**
   - Lovdata API, free public datasets (laws/regulations), licensed under NLOD 2.0 (attribution required). Dataset downloads: https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2 and https://api.lovdata.no/v1/publicData/get/gjeldende-sentrale-forskrifter.tar.bz2. The pack list is https://api.lovdata.no/v1/publicData/list. "Lovdata Open" is this file's name for those datasets, not a Lovdata product name. They are distinct from Lovdata's compiled database, which has database protection (HR-2019-1725-A)
   - Stortinget API (preparatory works)
   - Domstoladministrasjonen (rulings)
   - EUR-Lex SPARQL (EU law)
2. **Sign a data sharing agreement with Domstoladministrasjonen** for structured access to court rulings
3. **Do not copy from Lovdata's paid database** — only open sources and primary sources
4. **Publish the law graph as open data on data.norge.no** under CC0 or CC BY 4.0
5. **Conduct a DPIA and involve Datatilsynet early**
6. **Get external legal counsel to confirm** the analysis in the strategy doc — this is the largest project risk

### ⚠️ Architect's notes (for our future work)

- The distinction between **Lovdata Stiftelsen (the compiled database, protected under database rights; HR-2019-1725-A)** and the **free public datasets** is subtle but critical. Law texts in those datasets are open under **NLOD 2.0**, which requires attribution. Pack list: https://api.lovdata.no/v1/publicData/list. Consolidated laws: https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2. Central regulations: https://api.lovdata.no/v1/publicData/get/gjeldende-sentrale-forskrifter.tar.bz2. "Lovdata Open" is this file's name for that free API, not a Lovdata product name. Any source-selection diagram must keep the open texts and the protected compilation separate.
- "Direct from the courts" means via DA's systems — **not** from Lovdata's republished rulings, even though Lovdata is also a primary publication channel for many rulings. This may complicate completeness; data sharing agreement with DA is the path.
- The DPIA is non-trivial because automated anonymization with NER is itself a high-risk processing activity. Plan for Datatilsynet consultation, not just notification.

---

## Part 03: Architecture

*Original file: `03_architecture.md`. Topic keywords: kunnskapsgraf, knowledge graph, apache age, vllm, postgres, qdrant, ELI, akoma ntoso, RAG, NorBERT, NorMistral, k3s. Source: `Lovgraf_Norge_Digdir_Strategi.pdf`, section 3.*

**03 — Scalable Architecture: Open Source, Local Data Center**

> **Current OGL decisions (supersede this section).** The four-layer stack below is the April 2026 charter proposal. It is kept. [`docs/architecture.md`](../architecture.md) supersedes it on three points: PostgreSQL 17 + Oxigraph (preliminary, pending the benchmark rerun) instead of Apache AGE; the deterministic Lovdata XML extractor first, with an LLM only for hard cases; a dual-track temporal model with validity on the law node. pyshacl is the CI/publication gate. `law_graph_agent` is strictly structure-only. See [Relationship to this repository](#relationship-to-this-repository).

The architecture is designed to run in DigDir's own data center with **local LLM inference**, no dependency on cloud services. Everything is open source.

### 3.1 The four layers

| Layer | Function | Main components | License |
|-------|----------|-----------------|---------|
| **1 — Ingest** | Harvest and store raw data from legal sources | Apache Airflow, MinIO | Apache 2.0 (Airflow); AGPL-3.0 (MinIO) |
| **2 — NLP** | Reference extraction, classification, anonymization | spaCy, NorBERT, vLLM + Mistral/NorMistral | MIT / Apache 2.0 |
| **3 — Graph** | Store relationships, embeddings, metadata | Apache AGE, Qdrant, PostgreSQL | Apache 2.0 (AGE, Qdrant); PostgreSQL License |

> **Editor's note:** The charter's Vedlegg B lists MinIO as AGPL v3, and the MinIO server is AGPL-3.0. An earlier draft of this table put Apache 2.0 on the whole ingest row and left a stray "AGPL" on the graph row. AGE and Qdrant are Apache 2.0. The graph-store choice itself is superseded; see the note at the start of this part.
| **4 — API/UI** | Expose data, visualize, chat interface | FastAPI, Apache Superset, Open WebUI | MIT / Apache 2.0 |

### 3.2 Layer 1 — Data ingestion

**Apache Airflow** orchestrates scheduled jobs (DAGs) that fetch data from legal sources.

Typical frequency:
- Daily check against the Lovdata API free public datasets for new/changed laws (NLOD 2.0). Pack list: https://api.lovdata.no/v1/publicData/list. Laws pack: https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2. "Lovdata Open" elsewhere in these notes is this file's name for those datasets.
- Weekly fetch from Stortinget API
- Monthly synchronization against EUR-Lex

All raw data is stored in **MinIO** (open source, S3-compatible object storage) as a data lake for traceability.

**Why MinIO matters:** raw-data immutability gives you a clean audit trail. If a downstream NLP model is updated, you can reprocess from raw without re-fetching from sources — this is essential for reproducibility in a system that public administration depends on.

### 3.3 Layer 2 — NLP pipeline with local LLM inference

> **Current OGL decisions (supersede this section).** Extraction on main is the deterministic Lovdata XML extractor first. An LLM is used only for hard cases. The vLLM tasks below that interpret ambiguous references, classify relation types, or generate summaries are not `law_graph_agent`. That agent is strictly structure-only: statutory structure, conditions and references, with no interpretation and no optimization. Summarising, simplification, chat (Haystack, Open WebUI) and other LLM agents sit above the graph as separate, reviewable layers.

This layer does the intelligent processing of legal texts.

#### spaCy + NorBERT
**NorBERT** is a Norwegian language model trained by the National Library. Together with spaCy, it handles Named Entity Recognition (NER) and reference extraction from legal texts. The model recognizes patterns like *"jf. § 28"*, *"etter forvaltningsloven § 35 tredje ledd"*, etc.

#### vLLM + Mistral/NorMistral
**vLLM** is a high-efficiency inference engine for large language models. Running a 7B–13B model locally on GPU handles more complex tasks: interpreting ambiguous references, classifying relation types (legal basis vs. exception vs. amendment), and generating summaries.

#### Haystack (RAG pipeline)
Connects the LLM to the document base so users can ask natural-language questions against the law graph.

#### Apache Kafka
Handles message flow between components for horizontal scalability.

### 3.4 Layer 3 — Graph database and vector store

> **Current OGL decisions (supersede this section).** The graph store on main is PostgreSQL 17 as the bitemporal source of truth, with Oxigraph as the RDF/SPARQL projection, instead of Apache AGE. That choice is preliminary, pending the benchmark rerun. The temporal model is dual-track (transaction time and valid time), with validity on the law node. The charter sentences below, including `gyldig_fra` / `gyldig_til` on every object, are kept as the proposal. They do not describe the current decision.

#### Apache AGE
A graph database extension for PostgreSQL (Apache 2.0 license) supporting both SQL and Cypher queries. Alternative: Neo4j Community Edition, but with cluster operation limitations.

> **Architect's note:** AGE on Postgres is a smart pick. It avoids the licensing problems of Neo4j Enterprise while letting you keep transactional integrity, backup tooling, and DBA skills you already have. For a public-sector system that needs auditability, this is the right tradeoff.

#### Qdrant
Open vector store for semantic search on legal texts — *"find laws similar to this provision"* — even without explicit cross-references.

#### PostgreSQL with temporal versioning
Every object in the graph gets `gyldig_fra` and `gyldig_til` (valid-from / valid-until) timestamps.

> **CRITICAL:** Lawyers need to know what was in force at a specific point in time. Adding temporal versioning **after** the graph is built is extremely costly. Build it in from day one. (This is also Recommendation #3 in section 7.)
>
> **Editor's note (charter inconsistency):** This "from day one" requirement disagrees with the phase table in Part 06, which places temporal versioning in months 7–9. Both come from the charter. The current repository decision is the dual-track model with validity on the law node, not a date on every object. See the superseding note at the start of this section.

#### ELI and Akoma Ntoso
The graph is built according to the **European Legislation Identifier (ELI)** and the **Akoma Ntoso** standard for legal documents. This gives interoperability with the EU and other Nordic countries.

### 3.5 Layer 4 — API and user interface

| Component | Role |
|-----------|------|
| **FastAPI** | Exposes graph data via REST and GraphQL. Example: `GET /api/v1/lover/forvaltningsloven/referanser` |
| **Apache Superset** | Visual dashboard for exploring the graph — centrality analysis, reference networks, timelines |
| **Open WebUI** | ChatGPT-like interface where users ask legal questions against the graph. All local. |
| **Keycloak** | Authentication and authorization (OIDC/SAML) |
| **k3s** (lightweight Kubernetes) | Orchestrates all containers in the data center |

### 3.6 Infrastructure requirements

For local LLM inference with a 7B model: **minimum 2× NVIDIA A100 (80 GB)** or equivalent. For a 70B model: 4–8 GPUs.

**Recommendation: start with a 7B model** (NorMistral) — more than sufficient for reference extraction.

(Detailed hardware spec is in `06_pilot_plan.md` §6.5.)

### 3.7 Reference architecture: Kunnskapsmotoren from Brønnøysundregistrene

A concrete Norwegian reference example already exists. A developer associated with Brønnøysundregistrene has built a **"Kunnskapsmotor"** (`veronahe.no/rdf/builder.html`) showing how public data can be structured as an interactive knowledge graph.

The tool is built on Norwegian standards:
- **SKOS-AP-NO** (concepts and terminology)
- **CPSV-AP-NO** (public service descriptions)

…and visually demonstrates how nodes for concepts, services, events, rules, organizations, and datasets connect.

**Why this is directly relevant:**
- SKOS-AP-NO is DigDir's own standard for concept descriptions — the law graph should use it for legal concepts
- CPSV-AP-NO describes public services and their legal basis — natural bridge between law graph and service catalog
- DCAT-AP-NO describes datasets — the law graph itself should be described as a DCAT dataset on data.norge.no
- Brønnøysundregistrene is a natural pilot partner — they already think in RDF/graph structures and manage Enhetsregisteret

#### Architectural implication
The law graph's data model should be built on:

```
ELI (legal identification)
+ SKOS-AP-NO (concepts)
+ CPSV-AP-NO (service connections)
+ DCAT-AP-NO (dataset descriptions)
```

This gives a **coherent semantic infrastructure** where laws, concepts, services, and datasets are connected in **one graph** — not just a search system for legal texts, but a complete knowledge graph over Norwegian public administration.

### Architect's notes (for our future work)

- **The 4-layer model maps cleanly to standard enterprise architecture domains:** ingest = data integration, NLP = data refinement, graph = master data + semantic layer, API/UI = service layer. Useful framing when talking to traditional EA stakeholders.
- **Single-vendor risk is low** — every component has multiple credible alternatives. AGE could become Neo4j; vLLM could become TGI; Qdrant could become Weaviate or Milvus. Keep this optionality in the build.
- **The "local data center" decision is doing several jobs at once:** sovereignty (no Schrems II exposure), cost predictability, security posture (rulings contain sensitive data), and a credibility signal for public-sector adoption. Don't trade it away for marginal cost savings.
- **What's NOT in the architecture (yet):** event sourcing for graph mutations, formal SHACL validation runtime, data lineage tracking beyond MinIO snapshots, and federated identity for cross-government access. These are likely needed before scaling beyond the pilot.

---

## Part 04: Governance model

*Original file: `04_governance_model.md`. Topic keywords: open core, certification, governance, layered model, sustainability. Source: `Lovgraf_Norge_Digdir_Strategi.pdf`, section 4.*

**04 — Governance Model: Open Core + Certification + Governance**

The strategic insight: **the value in modern data infrastructure does not lie in proprietary platform control, but in standard-setting, certification, and governance.** This is directly transferable to the law graph.

### 4.1 Layered model for the law graph

The graph should be organized in layers with different openness and accountability:

| Layer | Content | DigDir's role |
|-------|---------|---------------|
| **Layer 0 — Open core** | Graph data over laws, regulations, references | Open data on data.norge.no |
| **Layer 1 — Quality assurance** | Validation, SHACL rules, traceability | Certified data quality |
| **Layer 2 — Integration** | Connection to case management systems and services | Reference architecture and guidance |
| **Layer 3 — AI services** | Legal AI agents, regulatory analysis, RAG | Approved agent runtime |

> **Note on naming:** This "layered model" (Layers 0–3) is *governance layering*, not the same as the **5-layer Forvaltningstvilling vision** (regulation → consequence → services → casework → budget). Don't confuse them in conversation. One is about *what's connected*, the other is about *how trust and control are structured around the connections*.

### 4.2 Certification as a trust anchor

Public administration requires **high trust in data foundations** for casework. Third-party certification of the law graph's data quality, traceability, and governance — for example through **DNV** or equivalent — would give the administration the necessary confidence to base decisions on the graph.

DigDir has the competence and mandate to define such quality requirements through its work on information management and **"Orden i eget hus"** (Order in one's own house).

### 4.3 Open core + governance = sustainability

The most important principle:

> **Open source and open data do not mean loss of control — they mean control is moved from code-ownership to standard-setting, certification, and governance.**

For DigDir this means:
- The **law graph itself** should be published as open data
- **Quality assurance, updating, and governance** remain DigDir's core task

This is consistent with the government's data policy: data shall be opened when it can be and shielded when it must be.

### Architect's notes (for our future work)

- **This is the right operating model**, but it's also the part most likely to be misunderstood in stakeholder conversations. "We're giving away the asset" is the predictable critique. The counter-framing: *the asset is the certified-current state of the graph, not the bytes in it. A stale copy of open data has no value.*
- **Certification is the most underdeveloped part of the document.** "DNV or equivalent" is hand-wavy. Real questions: certifying *what exactly* — data quality? governance processes? Both? Against what standard? ISO/IEC 25012 (data quality)? ISO 27001 (security)? A bespoke DigDir scheme? This needs to be a workstream, not a footnote.
- **"Approved agent runtime" (Layer 3) is a sleeper item.** This is essentially saying DigDir would certify which AI agents are trusted to read/write to the graph. That's a meaningful piece of public infrastructure — and a potential lever to set norms for AI in Norwegian government.
- **Missing from this section:** governance of *changes* to the graph schema itself. Who decides when a new relation type is added? When ELI is upgraded? Schema governance is where most knowledge-graph projects fail in year 2–3.

---

## Part 05: Use cases

*Original file: `05_use_cases.md`. Topic keywords: UC1, UC2, UC3, UC4, UC5, value examples, konsekvensanalyse, regelverk, EØS, AI agent, CPSV. Source: `Lovgraf_Norge_Digdir_Strategi.pdf`, section 5.*

**05 — Use Cases (Value Examples)**

These five use cases were chosen to demonstrate the law graph's value across user groups and to validate the technical architecture end-to-end. Each one tests specific architectural layers.

### UC1 — Consequence analysis at law change

**User:** Caseworker in a ministry preparing a law amendment

**Problem:** When forvaltningsloven is amended, the caseworker must manually map all regulations and laws that reference the amended provisions. Today this is largely manual.

**Solution:** The law graph gives instant overview of all nodes referencing a given paragraph. The caseworker types *"forvaltningsloven § 28"* and gets a complete list of laws, regulations, circulars, and rulings affected.

**Tests:**
- Layer 1 — data ingest from Lovdata API
- Layer 2 — reference extraction with spaCy/NorBERT
- Layer 3 — graph search with Apache AGE *(charter proposal; superseded by PostgreSQL 17 + Oxigraph — see Current OGL decisions in Part 03)*
- Layer 4 — FastAPI + Superset visualization

**Measurable result:** Time reduction from days to minutes. Number of "missed" references vs. manual review.

> **Architect's note:** This is the **anchor use case**. It's the most legible to ministry stakeholders, validates the full vertical stack, and the success metric (missed references) is directly auditable. Lead with this in any executive conversation.

---

### UC2 — Regulatory navigation for municipalities

**User:** Lawyer or caseworker in a Norwegian municipality

**Problem:** Municipalities navigate a complex interplay between laws, regulations, and circulars. Plan- og bygningsloven alone has hundreds of links to other regulations.

**Solution:** Through Open WebUI the caseworker asks *"Which requirements apply to building permits in the shore zone?"* and gets an answer with references to relevant paragraphs, regulations, and case law — all with traceable links.

**Tests:**
- RAG pipeline (Haystack + vLLM)
- Vector search (Qdrant)
- Temporal versioning (correct law text for the right point in time)

**Measurable result:** User survey among pilot municipalities. Quality measurement on reference precision.

---

### UC3 — EEA regulatory linking

**User:** EU/EEA advisor in ministry or directorate

**Problem:** Norwegian implementation of EU directives requires overview of which Norwegian provisions implement which directive provisions. This connection is currently unstructured.

**Solution:** The law graph connects to **EUR-Lex** (which already has graph structure via the **CELLAR** database) through the **ELI standard**. Users can navigate from an EU directive to all Norwegian implementing provisions and vice versa.

**Tests:**
- ELI data model
- EUR-Lex SPARQL integration
- Connection logic between Norwegian and European source material

**Measurable result:** Share of correctly mapped EU–Norway connections for selected directive areas (e.g., GDPR / personopplysningsloven).

---

### UC4 — Legal AI agent for regulatory simplification

> **Current OGL decisions (supersede this section).** UC4 is a charter proposal for a later layer. It is not part of `law_graph_agent`. That agent is strictly structure-only: statutory structure, conditions and references, with no interpretation and no optimization. Any agent that summarises, simplifies, or proposes reforms sits above the graph as its own reviewable layer. The proposal text below is kept.

**User:** Regulatory department in a ministry

**Problem:** Norway has 800+ active laws and thousands of regulations. The government has repeatedly expressed a desire for regulatory simplification, but finding overlap and contradictions is enormously time-consuming.

**Solution:** An AI agent runs **centrality analysis** (PageRank-like algorithms) on the law graph to identify provisions that are disproportionately heavily referenced, potentially contradictory, or obsolete. The agent generates simplification proposals with full traceability.

**Tests:**
- Graph algorithms
- LLM-based analysis
- Agent orchestration with **MCP** (Model Context Protocol)

**Measurable result:** Number of identified simplification opportunities. Quality assessment of AI-generated proposals by legal experts.

> **Architect's note:** This is the most ambitious use case and the one most likely to generate political attention (positive *and* negative). Legal experts will rightly be skeptical of an AI suggesting which laws to repeal. The framing must be: *the agent surfaces candidates, humans decide*. Build the audit trail before building the agent.

---

### UC5 — Connection between law graph and public services (CPSV)

**User:** Service owner in directorate or municipality, plus citizens via digital self-service

**Problem:** Public services are anchored in laws and regulations, but the connection between service description and legal basis is currently manual and often outdated. When a law changes, the service catalog isn't necessarily updated. Citizens searching for services don't automatically get a reference to current regulation.

**Solution:** The law graph connects to public service descriptions via **CPSV-AP-NO** (Core Public Service Vocabulary), as already demonstrated in Kunnskapsmotoren from Brønnøysundregistrene. Each public service (e.g., "byggetillatelse") connects directly to its legal basis as nodes in the law graph. When a law changes, the system can automatically flag which service descriptions are potentially affected.

**Tests:**
- SKOS-AP-NO integration for concepts
- CPSV-AP-NO for service connections
- DCAT-AP-NO for dataset descriptions
- Brønnøysundregistrene's Enhetsregisteret as organization source
- Builds directly on Kunnskapsmotoren's graph visualization

**Pilot partner:** Brønnøysundregistrene (already has RDF competence and the Kunnskapsmotor prototype), possibly in collaboration with a pilot municipality.

**Measurable result:** Number of services with automated legal basis connection. Time to identify services affected by law change. Quality of automatically generated alerts vs. manual review.

> **Architect's note:** UC5 is where the project most clearly demonstrates **strategic value beyond legal tech**. It connects regulation to operational services, which is the bridge to layers 4 and 5 of the long-term vision (casework, budget). This is the use case to pitch to anyone who doesn't care about legal informatics for its own sake.
>
> **BRREG partnership has explicit mandate support:** The 2020 NFD instruction to BRREG (see `13_brreg_mandate.md`) directs BRREG to prioritize cooperation with **DigDir and Skatteetaten**. UC5 partnership is not asking for a favor — it's invoking BRREG's own instruction. Formalize as a written cooperation agreement. The requirement sits in the instruction's section "Samarbeid med andre virksomheter" (unnumbered in the PDF): cooperation agreements with other state bodies must set out work tasks, preconditions and responsibility clarifications (*arbeidsoppgaver, forutsetninger og ansvarsavklaringer*). Punkt 2.2.5 is a different rule, about the professional responsibility for register laws being split between ministries. It is not the cooperation-agreement rule.

---

### Cross-cutting observations

- **UC1 + UC2** are the "must-win" pilots for ministry and municipal stakeholders respectively
- **UC3** is the credibility play — proves the architecture is internationally interoperable
- **UC4** is the moonshot — biggest upside, biggest political risk
- **UC5** is the strategic bridge — connects legal infrastructure to service infrastructure

The strategy doc references a **UC6** (SSB-data coupling) in section 7 recommendations and section 8, but it isn't formally specified as a use case in section 5. Worth tracking as an implicit sixth use case — see `11_open_questions.md`.

---
## Part 06: Pilot plan

*Original file: `06_pilot_plan.md`. Topic keywords: phases, team, infrastructure, GPU, hardware, agentic team, dependencies, costs. Source: `Lovgraf_Norge_Digdir_Strategi.pdf`, section 6.*

**06 — Pilot Plan: 12-Month Full-Scale Pilot**

### 6.1 Phase breakdown

| Phase | Timeline | Deliverable | Use cases |
|-------|----------|-------------|-----------|
| **1 — Foundation** | Months 1–3 | Data pipeline, graph database, NLP pipeline for laws and regulations | UC1 (partial) |
| **2 — Expansion** | Months 4–6 | Court rulings, preparatory works, RAG pipeline, Open WebUI | UC1 + UC2 |
| **3 — EEA linking** | Months 7–9 | EUR-Lex integration, ELI standard, temporal versioning | UC3 |
| **4 — AI agents** | Months 10–12 | Agent runtime, MCP, centrality analysis, regulatory simplification | UC4 |
| **5 — CPSV linking** | Months 10–12 (parallel) | SKOS/CPSV integration, service catalog, Brønnøysund connection | UC5 |

> **Editor's note (charter inconsistency):** Phase 3 (months 7–9) is EEA linking here, while the layer table in Part 01 puts Lag 2 (SSB / consequence) in those same months. This table also places temporal versioning in months 7–9, while §3.4 and Recommendation 3 say to build it in from day one. Both schedules come from the charter. They are not reconciled here. The current repository decision is the dual-track temporal model with validity on the law node (see Part 03).

### 6.2 Critical dependencies

These must be tracked actively — slippage on any of them blocks the corresponding phase:

- ✅ **Data sharing agreement with Domstoladministrasjonen** in place before phase 2
- ✅ **GPU infrastructure** (minimum 2× NVIDIA A100) available before phase 1
- ✅ **DPIA completed** before rulings included in phase 2
- ✅ **Legal counsel (external)** to confirm analysis in chapter 2 — this is the largest project risk
- ✅ **Pilot municipalities** (2–3) recruited in phase 1 for UC2
- ✅ **Brønnøysundregistrene cooperation** formalized for UC5

> **Architect's note:** The DA agreement and the DPIA are the two items most likely to slip. Both involve external stakeholders with their own timelines. Start them in week 1 of phase 1, not when phase 2 begins.

### 6.3 Team composition

The pilot needs a **small, interdisciplinary core team** reinforced with agentic AI support. The point is that AI agents replace the need for *more* specialist roles, not that the team works without technical competence.

| Role | Headcount | Responsibility | Agentic support |
|------|-----------|----------------|-----------------|
| **Project lead / Enterprise architect** | 1 | Overall architecture, stakeholder management, phase plans | AI agent generates status reports, dependency analysis, risk matrices |
| **NLP/ML engineer** | 1 | spaCy/NorBERT pipeline, reference extraction, model training | AI code generation (Claude Code) for pipeline code, test generation, model tuning |
| **Data/graph engineer** | 1 | Apache AGE, Qdrant, data pipeline, Kafka, ELI data model *(AGE is the charter proposal; superseded by PostgreSQL 17 + Oxigraph — see Part 03)* | AI agent for data validation, SHACL rules, automatic graph quality control |
| **DevOps/Infra engineer** | 1 | k3s, GPU setup, vLLM, MinIO, Keycloak, monitoring | AI agent for infra monitoring, auto-scaling, fault diagnostics |
| **Lawyer (legal informatics)** | 0.5 | Legal QA, DPIA, data sharing agreements, copyright | AI agent for reference checking, consequence analysis on law changes |
| **UX/Frontend developer** | 0.5 | Open WebUI customization, Superset dashboard, UX | AI code generation for React components, dashboard config |
| **External legal counsel** | Contract | Copyright analysis, database protection, GDPR advice | None — requires human legal judgment |

**Total core team:** 5 FTEs + external legal counsel.

With agentic support this matches the capacity of a traditional team of 8–10 people. Team should be organized as a **product team with two-week sprints**.

> **Architect's note:** "5 FTE = 8–10 traditional FTEs", and the "15–20 people without agents" sentence below, are the architect's unsourced estimates. They are not measured figures and they are not stated as measurements in the source document.

### 6.4 Agentic working model

AI agents are **not just support tools** — they are the production machinery that builds and maintains the Forvaltningstvilling. Without agents, the project would require 15–20 people. With agents, 5 humans achieve the same, because the agents do the heaviest work.

#### Graph construction — the agents' core task

> **Current OGL decisions (supersede this section).** The agent table below is the charter proposal. It is kept. [`core/agents/law_graph_agent`](../../core/agents/law_graph_agent/) (Phase 1, on main) is strictly structure-only: statutory structure, conditions and references. No interpretation and no optimization. See [`mission.md`](../../core/agents/law_graph_agent/mission.md). The classification agent, the SSB linking agent, the CPSV linking agent, and any summarising or simplification agent sit above the graph as separate, reviewable layers. They are not part of `law_graph_agent`. Extraction on main is the deterministic Lovdata XML extractor first, with an LLM only for hard cases. Lag 2 linking on main is two-tier (topic crosswalk, plus curated links for cross-cutting tables such as 14746).

The most labor-intensive task is reading thousands of legal texts, identifying all cross-references, classifying relation types, and building the graph. Manually this would require a team of lawyers reading and annotating for months. With agents:

| Agent | Function |
|-------|----------|
| **Ingest agent** | Reads legal texts from APIs (Lovdata, Stortinget, domstol.no), parses structure (law → chapter → paragraph → subsection) and creates graph nodes automatically |
| **Reference extraction agent** | Reads each paragraph and identifies all references to other legal sources — *"jf. forvaltningsloven § 28"*, *"i medhold av plan- og bygningsloven § 20-1"* — and creates edges between nodes. Uses spaCy/NorBERT for pattern recognition and vLLM for ambiguous cases |
| **Classification agent** | Determines relation type for each edge — legal basis, exception, amendment, interpretation reference? This nuance is what makes the graph legally useful, not just a link collection |
| **SSB linking agent** | Analyzes legal texts to identify which SSB tables are relevant to each provision — e.g., links plan- og bygningsloven to building statistics, barnevernloven to child and family statistics |
| **CPSV linking agent** | Connects legal bases to public service descriptions via CPSV-AP-NO. When a new service is registered or a law changes, the agent updates the connections |
| **Quality control agent** | Verifies that each extracted reference actually exists in the source text, that all nodes have required metadata (ELI identifier, valid_from/valid_to), and that the graph is consistent against SHACL rules |

**Pipeline:** ingest → extraction → classification → linking → quality control.

**Humans don't do grunt work — they do the hard work:** define rules, judge edge cases, approve quality.

#### Maintenance and team support

In addition to graph construction, agents handle ongoing operations:
- **Coding and testing** — Claude Code generates pipeline code, unit tests, integration tests. Developers review and improve.
- **Infrastructure monitoring** — agent watches GPU utilization, Kafka queue lengths, vLLM performance — alerts on anomalies
- **Documentation** — AI agent auto-generates technical docs, API specifications, user guides from the codebase
- **Change detection** — agent checks daily whether laws or regulations have changed, updates the graph automatically — the Forvaltningstvilling stays current without manual effort

### 6.5 Infrastructure and data center

All infrastructure runs in DigDir's local data center. **No data sent to external cloud services.**

#### 6.5.1 GPU server for LLM inference

| Component | Specification |
|-----------|---------------|
| GPU | 2× NVIDIA H100 80 GB HBM3 (SXM5) — alternatively 2× A100 80 GB for lower cost |
| Total GPU memory | 160 GB (sufficient for 7B–13B FP16 with large KV cache, or 70B INT4-quantized) |
| GPU interconnect | NVLink 4.0 (900 GB/s) for tensor parallelism between GPUs |
| CPU | 2× AMD EPYC 9454 (48-core) or Intel Xeon w9-3495X |
| RAM | 512 GB DDR5 ECC (for spaCy/NLP pipeline and Kafka buffers) |
| Storage | 4× 3.84 TB NVMe SSD in RAID-10 (for MinIO data lake and model weights) |
| Network | 2× 100 GbE (to Kubernetes cluster) |
| Power | ~2–3 kW per server (H100 TDP: ~700W per GPU) |
| Inference engine | vLLM with tensor parallelism over both GPUs |

#### 6.5.2 Application servers (Kubernetes cluster)

| Component | Specification |
|-----------|---------------|
| Cluster | 3 worker nodes for k3s (lightweight Kubernetes) |
| CPU per node | AMD EPYC 9354 (32-core) or equivalent |
| RAM per node | 128 GB DDR5 ECC |
| Storage per node | 2× 1.92 TB NVMe SSD |
| Runs | FastAPI, Apache Superset, Open WebUI, Keycloak, Kafka, Airflow |

#### 6.5.3 Database server

> **Current OGL decisions (supersede this section).** The "PostgreSQL + Apache AGE" row below is the charter proposal and is kept. The current graph store is PostgreSQL 17 + Oxigraph (preliminary, pending the benchmark rerun). See Part 03.

| Component | Specification |
|-----------|---------------|
| PostgreSQL + Apache AGE | Dedicated server: 64-core CPU, 256 GB RAM, 4× 3.84 TB NVMe SSD RAID-10 |
| Qdrant (vector store) | Runs as container on Kubernetes cluster (32 GB RAM allocated) |
| MinIO (object storage) | Can run on dedicated server or Kubernetes — needs 10+ TB for raw data |

#### 6.5.4 Combined infrastructure overview

| Server | Count | GPU | RAM | Storage |
|--------|-------|-----|-----|---------|
| GPU server (inference) | 1 | 2× H100 80GB | 512 GB | 15 TB NVMe |
| k3s worker nodes | 3 | None | 128 GB × 3 | 4 TB × 3 |
| Database server | 1 | None | 256 GB | 15 TB NVMe |
| **Total** | **5 servers** | **2 GPUs** | **1.15 TB** | **42 TB** |

**Estimated total hardware cost:** 500,000–1,000,000 NOK depending on supplier and H100 vs. A100 choice.
**Annual operating costs** (power, cooling, maintenance): ~150,000–250,000 NOK.
**All software components are open source and license-free.**

> **Editor's note:** "License-free" is the proposal's wording. MinIO server is AGPL-3.0 (charter Vedlegg B: AGPL v3), so that component carries copyleft obligations. See the licence correction in Part 03.

#### 6.5.5 Alternative: start small, scale on demand

If DigDir wants to start the pilot with the lowest possible investment, phases 1–2 can run on a simpler config:
- 1 GPU server with 2× A100 80 GB (cheaper than H100)
- 2 worker nodes (instead of 3)
- Database running on one of the worker nodes

A 7B model like NorMistral runs comfortably on a single A100 80 GB with 50+ GB free for KV cache. Upgrade to full configuration when phases 3–5 start and concurrent users increase.

### Architect's notes (for our future work)

- **The "5 FTE + agents = 8–10 traditional FTEs" claim is the architect's unsourced estimate.** It is not a measured figure. It will be challenged by anyone used to traditional public-sector procurement. Have evidence ready before treating it as a planning number: comparable open-source legal-graph builds, agent productivity studies.
- **Hardware costs are remarkably low** for what's being built. 500k–1M NOK is well under most ministry-level IT line items. This is a strategic point — the bottleneck isn't capex.
- **What's missing from the pilot plan:**
  - User research / co-design phase before phase 1 (who validates UC1's "missed references" baseline?)
  - Security accreditation timeline (typically 3–6 months for sensitive public sector systems)
  - Plan for transition from pilot to operations (handover criteria, support model)
  - Change management for end users (jurists, caseworkers) — the tool only works if they trust it
- **The two-week sprint cadence is right**, but for a 12-month pilot you also need **quarterly stakeholder reviews** with formal go/no-go decisions. Otherwise scope creep is guaranteed.

---

## Part 07: Recommendations

*Original file: `07_recommendations.md`. Topic keywords: recommendations, decisions, kickoff, ELI, temporal, primary sources, NorMistral, SSB. Source: `Lovgraf_Norge_Digdir_Strategi.pdf`, section 7.*

**07 — The 10 Strategic Recommendations**

These are the actionable recommendations from the strategy document. Treat them as decisions to validate at project kickoff.

### 1. Legal clarification first
Get **external legal confirmation** that the planned data acquisition strategy does not infringe database protection. **This is the largest project risk.**

> Architect's note: This should be a written legal opinion, not just verbal advice. It becomes part of the project's audit trail and protects DigDir if challenged later.

### 2. Start with laws and regulations
These are **completely unproblematic legally** and provide the substrate to validate the architecture before adding court rulings.

> Architect's note: This is the right phasing for legal *and* technical reasons. Laws and regulations have cleaner structure than rulings, so the NLP pipeline matures on easier data first.

### 3. Temporal versioning from day 1
Adding this **after** the graph is built is extremely costly. **Build it into the data model from the start.**

> **Editor's note (charter inconsistency):** This recommendation says temporal versioning is in the model from the start. The phase table in Part 06 places it in months 7–9. Both come from the charter. The current decision is the dual-track model with validity on the law node (Part 03), which supersedes "every object gets gyldig_fra / gyldig_til".

> Architect's note: This is the single most important architectural decision in the whole document. Get this wrong and you have to rebuild the graph in year 2.

### 4. Use the ELI standard
Provides interoperability with EU and Nordic countries from day one.

> Architect's note: ELI is a non-negotiable. Without it, UC3 (EEA linking) cannot work, and the project loses its international relevance.

### 5. Start with a 7B model
**NorMistral** or equivalent is more than sufficient for reference extraction and costs significantly less in hardware than 70B models.

> Architect's note: This is correct, but build the pipeline so the model is *swappable*. New Norwegian models will appear during the 12-month pilot. Don't lock model size into the architecture.

### 6. Publish as open data
The law graph should be **DigDir's flagship dataset on data.norge.no**.

> Architect's note: This needs licensing decided early — CC0 vs. CC BY 4.0. CC0 maximizes downstream use; CC BY ensures attribution. The strategy doc mentions both without choosing.

### 7. Involve DA early
Domstoladministrasjonen's modernization program **"Digitale domstoler"** is a natural collaboration partner.

> Architect's note: This is a critical-path dependency (see Part 06 §6.2). Don't wait until phase 2 to engage.

### 8. Build on SKOS/CPSV/DCAT standards
The law graph should not just be a law database, but **a complete knowledge graph** that connects laws to:
- Concepts (SKOS-AP-NO)
- Services (CPSV-AP-NO)
- Datasets (DCAT-AP-NO)

Kunnskapsmotoren from Brønnøysundregistrene shows this is practically feasible.

> Architect's note: This is what differentiates the project from a "legal search engine" and makes it a true **digital twin**. Defend it against scope reduction pressure.

### 9. Respect HR-2019-1725-A
The Supreme Court ruling on database protection is binding law. **The entire data acquisition strategy must be built on primary sources, never on extracts from Lovdata's databases.**

> Architect's note: This is non-negotiable and shapes the data architecture (see Part 02).

### 10. Connect SSB data early
SSB Statistics Bank via PxWebApi v2 as an **MCP tool** in the RAG pipeline makes the law graph dramatically more valuable for decision-makers. Requires no change in the graph database — only an MCP integration in phase 2. **An open Claude Skill for SSB already exists.**

> Architect's note: This recommendation introduces an implicit UC6 (SSB coupling) that isn't formally listed in the use cases section. See Part 11. The MCP-tool approach is technically clean — it keeps statistical data in SSB's authoritative system rather than copying it into the graph.

---

### Architect's note: suggested kickoff decision sequence

> **Architect's note:** The sequence below is commentary ("If I were sequencing…"). It is not a decision in the source document and not a position of any named organisation.

If I were sequencing these for a kickoff workshop, I'd group them like this:

**Pre-conditions to validate (week 0):**
- #1 — External legal opinion ordered
- #4 — ELI standard adopted as non-negotiable
- #9 — Lovdata extraction explicitly forbidden in project charter

**Architectural decisions (week 1–2):**
- #3 — Temporal versioning in data model
- #5 — 7B model as starting point, swappable
- #8 — SKOS/CPSV/DCAT integration in scope

**Phasing decisions (week 2–4):**
- #2 — Start with laws and regulations
- #7 — DA engagement begins immediately
- #10 — SSB MCP integration scoped for phase 2

**Strategic decisions (month 2–3):**
- #6 — Open data licensing model decided (CC0 vs CC BY 4.0)

---

## Part 08: International landscape

*Original file: `08_international_landscape.md`. Topic keywords: open governance lab, international cooperation, ELI, SKOS, CPSV, DCAT, åndsverkloven §14. Source: `Lovgraf_Norge_Digdir_Strategi.pdf`, section 8.*

**08 — International Landscape: Open Source Projects for Governance**

The law graph should not be built in isolation. Internationally, open source projects are emerging that address exactly the same problem — making law machine-readable, interconnected, and accessible for AI-driven analysis.

By connecting to these projects, DigDir can both accelerate its own development and position Norway as a contributor in international development.

### 8.1 Open Governance Lab

**Open Governance Lab** (`opengovernancelab`) is an open source project building a complete, AI-driven "policy stack" for governance. It is built around an **agentic core** where all capabilities — law ingestion, ontology building, simulation, improvement proposals, UI development, infrastructure management — are implemented as agents or compositions of agents.

**Human–agent division of labor:**
- Humans contribute intention, constraints, and values
- Agents execute, integrate, simulate, and explain

This project is an example of the type of open source project that shares the same idea described in the strategy document.

#### Why it's directly relevant to DigDir's law graph

Open Governance Lab addresses the same architectural challenges:

| Their concept | DigDir's equivalent |
|---------------|---------------------|
| Connection between official statistics and law | Our SSB integration (UC6 / Recommendation #10) |
| Transparent simulations with legal and ethical constraints | Our consequence analysis (UC1) |
| Open user interface for proposals, evidence, and critique | Our Open WebUI approach (UC2) |
| **Outcome Accounts** and **Decision Records** | A traceability concept that **complements** our temporal versioning |
| Designed to deploy anywhere — inject laws and regulations, link statistics, run governance | Our local-data-center, primary-source approach |

> **Architect's note:** "Outcome Accounts and Decision Records" is the most interesting cross-pollination opportunity. It's a different tracing primitive than temporal versioning — temporal tells you *what was in force when*, decision records tell you *why a decision was made and what evidence informed it*. Both are needed for trustworthy public AI.

### 8.2 What DigDir can contribute internationally

Norway has unique conditions for contributing to international open source governance projects:

| Asset | Why it matters internationally |
|-------|-------------------------------|
| **Norwegian standards** (SKOS-AP-NO, CPSV-AP-NO, DCAT-AP-NO) | Among the most mature in Europe for semantic data management — could become reference implementations |
| **Åndsverkloven § 14** | One of the world's most liberal regimes for reuse of public legal information — a model others can learn from |
| **SSB's open API and Claude Skill** | Concrete example of national statistics linked to legal data — a pattern reusable in other countries |
| **DigDir's experience with data.norge.no and Felles datakatalog** | Practical competence in building national data catalogs |
| **Kunnskapsmotoren from Brønnøysundregistrene** | Norwegian RDF/graph competence that's internationally relevant |

### 8.3 Recommended phased engagement strategy

A trinnvis (stepwise) approach:

| Phase | Months | Activity |
|-------|--------|----------|
| **1–2** | 1–6 | **Focus on national pilot.** Build the law graph with Norwegian data and validate the architecture |
| **3** | 7–9 | **Establish contact** with Open Governance Lab and other relevant projects. Share experiences and architectural choices. Evaluate which arenas are relevant for DigDir to participate in |
| **4–5** | 10–12 | **Contribute actively** with Norwegian components to open projects — especially ELI integration, SKOS/CPSV modules, and SSB connection as MCP tool. **Publish DigDir's law graph code as open source** |

#### Two-sided gain

- **DigDir gets:** access to a broader development environment and international testing
- **The international community gets:** a concrete Nordic reference implementation with real data and production quality

### Architect's notes (for our future work)

- **The "contribute upstream" play is rare in Norwegian public-sector IT.** It's a real strategic differentiator. Most ministries view open source as something they consume, not something they shape. Lean into this framing.
- **Open Governance Lab needs to be vetted before deep engagement.** The strategy document describes it as relevant but doesn't establish institutional credibility (governance, funding, contributors, license, security posture). Recommended week-1 task: audit OGL's actual repo, governance, and contributor base before phase 3.
- **Strategic positioning question — Nordic federation:** Bygstad & D'Silva (2018) already proposed federating Sovereign Digital Platforms across Norway, Iceland, Denmark, Sweden, Finland under the Nordic Council of Ministers, with a "Nordic access point for global interoperability." See Part 12. The Nordic countries share legal traditions (forarbeider as primary source, similar administrative law), and Sweden has Skatteverket and Bolagsverket; Denmark has Virk.dk and CVR; Finland has Suomi.fi and YTJ — all SDP-class. The technical precondition for Nordic federation is **ELI compliance from day 1**, which the strategy already specifies. The political precondition is a working Norwegian pilot to point to. Phase 4 is the right time to start the Nordic conversation.
- **EU positioning:** if DigDir's ELI implementation is genuinely production-grade, it could become a referenced implementation in EU's evolving legal informatics infrastructure. Worth tracking the EU's "ELI Implementation Working Group."
- **Risk to manage:** open-sourcing Norwegian-specific NLP pipelines (NorBERT/NorMistral integrations) is fine, but be careful with data-cleaning rules that encode Norwegian legal interpretation choices. Those are policy decisions, and exporting them as defaults to other countries could be politically awkward.

---

## Part 09: External resources

*Original file: `09_external_resources.md`. Topic keywords: links, resources, lovdata, leximpact, rulemapping, altinn, brønnøysund, uio. Source: link list Jan Eivind Danielsen collected for the proposal (April 2026). Not issued or endorsed by Digdir.*

**09 — External resources collected for the proposal**

Jan Eivind Danielsen collected a curated link list for the proposal. It is his material, not a Digdir publication, and it is not issued or endorsed by Digdir. Below each link is annotated with what it is, why it matters to the project, and how it connects to the strategy document.

> ⚠️ **Important caveat:** The annotations were written with a knowledge cutoff of January 2026. Link content may have changed. For project-specific URLs, content is not always directly verifiable — annotations below are based on context clues and the topic. **Treat annotations as starting points, not authoritative summaries.** Please verify before citing in formal deliverables.

---

### 1. Reboot Democracy: Computational Law and AI in Government
**URL:** https://rebootdemocracy.ai/blog/computational-law-ai-government
**Type:** Blog post / position piece
**Likely relevance:** Conceptual framing for the Forvaltningstvilling vision. "Computational law" is the umbrella term for what the project is doing — turning legal text into computable structures. Reboot Democracy is associated with the **Berkman Klein Center / Harvard** ecosystem on democratic technology.
**How to use it:**
- Source for executive briefings and op-eds explaining *why* this matters
- Citation for the broader international movement DigDir is joining
- Look for arguments DigDir can adopt or counter

---

### 2. Instruks for Brønnøysundregistrene
**URL:** https://www.regjeringen.no/contentassets/1e66264e32f64829a9fc969d233a7d33/instruks-for-bronnoysundregistrene3412409.pdf
**Type:** Norwegian government instruction document (NFD, 10.12.2020)
**Status:** ✅ **Read and analyzed** — see Part 13 for full analysis
**Relevance:** Defines BRREG's formal mandate. Critical because:
- UC5 (CPSV linking) names BRREG as pilot partner
- Kunnskapsmotoren (referenced architecturally in §3.7) comes from BRREG
- Any formal cooperation needs to fit BRREG's instruction

**Key finding:** The instruction explicitly directs BRREG to prioritize cooperation with **DigDir and Skatteetaten** — partnership for UC5 has direct mandate support. See Part 13 for details on Enhetsregisteret as common component, sikkerhetsloven implications, and the BRREG legal portfolio.

---

### 3. Altinn on GitHub
**URL:** https://github.com/altinn
**Type:** Code repository organization
**Relevance:** Altinn is Norway's central digital infrastructure for public services — the platform layer that the Forvaltningstvilling's UC5 (CPSV linking) ultimately needs to interoperate with. Many Altinn components are open source, providing a model for how DigDir publishes the law graph.
**How to use it:**
- Look at how Altinn structures its open-source repos (governance, contribution model)
- Identify reusable patterns for DigDir's own open-sourcing of the law graph (recommendation #6)
- Check whether Altinn already has machine-readable mappings between services and legal basis — this affects UC5 scope

---

### 4. Sovereign Digital Platform paper (ECIS 2018)
**Link:** shared as a private Google Drive link in the original list (omitted here)
**Public source:** a SlideShare slide deck, not the paper: https://www.slideshare.net/slideshow/sovereign-digital-platform-a-foundation-for-building-ecosystems/110097418. No record of the paper was found in the AIS eLibrary ECIS 2018 research papers. The Bygstad paper listed there is a different work, with Ole Hanseth: https://aisel.aisnet.org/ecis2018_rp/74/. A 2020 citation lists this paper as a short paper at the Platformization Workshop, Portsmouth (UK), 2018; see the bibliography of https://doi.org/10.48090/ciki.v1i1.891.
**Type:** Academic paper — Bygstad & D'Silva, "The Sovereign Digital Platform - A Strategic Option for Societal Development", ECIS 2018
**Status:** ✅ **Read and analyzed** — see Part 12 for full analysis
**Relevance:** **HIGH — primary conceptual reference** for the Forvaltningstvilling. Defines the Sovereign Digital Platform concept that frames what the project is. Provides Altinn case study (2003–2018) as success-pattern reference.

---

### 5. Sovereign Digital Platform slide deck (ECIS 2018)
**Link:** shared as a private Google Drive link in the original list (omitted here)
**Public source:** https://www.slideshare.net/slideshow/sovereign-digital-platform-a-foundation-for-building-ecosystems/110097418
**Type:** Slide presentation accompanying the paper above
**Status:** ✅ **Read and analyzed** — content merged into Part 12
**Relevance:** Same conceptual content as the paper, plus useful additions:
- Historical framing (Domesday Book 1086, Magnus Lagabøte 1274, Altinn 2003)
- "The platform visionaries" — Erik Fossum (BRREG), Svein Longva (SSB), Bjarne Hope (Tax)
- Nordic SDP federation diagram

The slide deck is the better source for executive briefings; the paper for academic citation.

---

### 6. Rule Mapping
**URL:** https://rulemapping.org/
**Type:** Project / methodology site
**Likely relevance:** "Rules as Code" / rule-mapping is the discipline of formalizing legal rules so they can be executed by software. This is directly adjacent to the law graph's relation classification work (UC4 simplification, agentic graph construction in pilot §6.4). Likely contains methodology, taxonomy of relation types, and possibly ontology references.
**How to use it:**
- Compare their relation taxonomy with the strategy doc's Appendix A (HJEMLER, HENVISER_TIL, TOLKER, etc.) — likely overlap and useful additions
- Source for "Rules as Code" framing in stakeholder communication

---

### 7. Lovdata API
**URL:** https://api.lovdata.no/
**Type:** Public API (free public datasets). "Lovdata Open" is this file's name for it, not a Lovdata product name.
**Licence:** NLOD 2.0 (attribution required) for the consolidated laws and central regulations. Dataset downloads: https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2 and https://api.lovdata.no/v1/publicData/get/gjeldende-sentrale-forskrifter.tar.bz2. Pack list: https://api.lovdata.no/v1/publicData/list. Lovdata's compiled database remains protected (HR-2019-1725-A).
**Critical relevance:** Primary data source for laws and regulations (recommendation #2, recommendation #9). These free public datasets are **distinct** from Lovdata's paid database protected under HR-2019-1725-A. Do not confuse them. The free texts are licensed under NLOD 2.0, which requires attribution.
**Architect's note:** Validate at project kickoff:
- API rate limits, terms of service
- Coverage (which laws/regulations are accessible? versioning?)
- Data formats (XML? Akoma Ntoso? Custom?)
- Whether it includes preparatory work links

---

### 8. LexImpact (France)
**URL:** https://leximpact.an.fr/
**Type:** French Assemblée Nationale legal-impact platform
**Relevance:** French equivalent of what UC1 (consequence analysis) aims at. LexImpact lets parliamentarians and analysts simulate the effect of proposed law changes. **Direct reference architecture for what the proposal describes, especially the ministry-facing parts.** The proposal is Jan Eivind Danielsen's proposal to Digdir. It is not a description of a Digdir project, and it is not issued or endorsed by Digdir.
**How to use it:**
- Functional benchmark for UC1
- Architecture patterns (they've been at this for years)
- Lessons learned — what works, what doesn't, how parliamentarians actually use it
- Potential international partnership candidate

---

### 9. "Limits 2018" — The Limits to Growth: Background and Exercise Suggestions
**URL:** https://modeling-the-environment.net/Limits%202018.pdf
**Type:** Academic teaching companion (Andrew Ford, "BWeb for Modeling the Environment")
**Status:** ✅ **Read** — content summarized below
**Actual content:** A short pedagogical companion to *The Limits to Growth* (Meadows et al., 1972) — describing the World3 system dynamics model, the s-shaped growth vs. overshoot scenarios, the historical reception of the book, and exercises for students working with World3.
**Relevance to Forvaltningstvilling:** Indirect but real. Three connection points:
1. **System dynamics as methodology** — The Limits work pioneered using simulation models with explicit assumptions to inform policy. UC4 (regulatory simplification) and the Open Governance Lab's "transparent simulations with constraints" sit in the same intellectual tradition.
2. **The "open to criticism" principle** — the companion text stresses that a model's assumptions and parameters are explicit and so open to criticism and modification. This is exactly the trust posture the Forvaltningstvilling needs for AI-generated outputs (UC4 simplification proposals, consequence analyses).
3. **The "Think Globally, Act Locally" framing** — Limits used a global model but emphasized local action. The Forvaltningstvilling's analogue: a national graph that supports local (municipal) action via UC2.

**How to use it:** Background reading for any conversation about *why* explicit, auditable models matter for public policy. Likely cited by Open Governance Lab and similar projects. Not core source material — helpful for framing UC4's epistemological commitments.

---

### 10. Jon Bing Centre / Jørn Sunde (UiO Faculty of Law)
**URL:** https://www.jus.uio.no/ior/personer/vit/jornosu/
**Type:** UiO researcher profile
**Relevance:** UiO's Faculty of Law, **Institutt for offentlig rett (IOR)**, has historically been Norway's home of *rettsinformatikk* (legal informatics). The named researcher is likely a domain expert.
**How to use it:** Potential external advisor for the project. The "external legal counsel" role in the team table (Part 06 §6.3) may well be filled by someone from this department. Worth a meeting in phase 1.

---

### 11. UiO Conference: "Rett fram — morgendagens infrastruktur" 2025
**URL:** https://www.jus.uio.no/forskning/omrader/rettshistorie/arrangementer/konferanser-seminarer/2025/rett-fram-morgendagens-infrastruktur.html
**Type:** Academic conference page (legal history department)
**Relevance:** "Tomorrow's infrastructure" framed by legal historians at UiO. This is exactly the audience that would have constructive critique on the Forvaltningstvilling. Conference papers and proceedings (if published) likely contain Norwegian academic perspectives directly relevant to the project's framing.
**How to use it:**
- Check if proceedings are published — adopt useful arguments and address objections
- Identify potential academic partners (UiO-IOR is the natural home in Norway)
- Understand what the legal-academic community is *worried* about — this is also where political pushback could originate

---

### Summary table

| # | Resource | Priority | Type | Status |
|---|----------|----------|------|--------|
| 1 | Reboot Democracy blog | Medium | Conceptual framing | Not yet read |
| 2 | BRREG instruks | High | Partnership doc | ✅ Read → Part 13 |
| 3 | Altinn GitHub | Medium | Reference patterns | Not yet read |
| 4 | SDP paper (ECIS 2018) | **HIGH — conceptual anchor** | Academic paper | ✅ Read → Part 12 |
| 5 | SDP slide deck (ECIS 2018) | **HIGH — exec briefings** | Slide deck | ✅ Read → Part 12 |
| 6 | rulemapping.org | High | Methodology | Not yet read |
| 7 | Lovdata API | **Critical** | Primary data source | Not yet investigated |
| 8 | LexImpact | **High** | Reference architecture | Not yet read |
| 9 | Limits 2018 | Low | Background | ✅ Read |
| 10 | UiO researcher (Jørn Sunde) | Medium | Potential advisor | Profile not fetched |
| 11 | UiO conference | Medium | Academic landscape | Not yet read |

---

### Architect's notes

- **The two Drive documents turned out to be the Sovereign Digital Platform paper + slides (Bygstad & D'Silva 2018).** This is the most important conceptual addition to the project framing — see Part 12. Bygstad is at UiO Dept. of Informatics; this connects directly to item #10 (UiO researcher) and the "natural academic advisory cluster" idea.
- **LexImpact is the most underexploited resource on this list.** France has been building this for the Assemblée Nationale for years. Even a 60-minute call with their team would compress months of trial-and-error.
- **Don't skip the UiO connection.** Norwegian rettsinformatikk has a long, deep tradition (Jon Bing was one of the field's pioneers). Building this without academic partnership would be a missed opportunity, *and* exposes the project to "outsider" critique. With Bygstad (Informatics) + Sunde (Public Law) + UiO conference attendees, there's a credible academic-advisory triad already implicit in the link list.

---
## Part 10: Glossary and standards

*Original file: `10_glossary_and_standards.md`. Topic keywords: ELI, Akoma Ntoso, SKOS-AP-NO, CPSV-AP-NO, DCAT-AP-NO, MCP, RAG, NER, SHACL, glossary. Source: synthesized from `Lovgraf_Norge_Digdir_Strategi.pdf` and architect's domain knowledge.*

**10 — Glossary and Standards Reference**

Quick reference for terminology and standards used across the strategy. Organized by category.

### Norwegian-specific

| Term | Definition |
|------|------------|
| **Forvaltningstvilling** | The "governance digital twin" — the core concept of the project |
| **Lovgraf** | "Law graph" — the knowledge-graph layer of the Forvaltningstvilling |
| **Lovdata Open** | This file's name for Lovdata's free public datasets (laws and regulations). Pack list: https://api.lovdata.no/v1/publicData/list. Downloads: https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2 and https://api.lovdata.no/v1/publicData/get/gjeldende-sentrale-forskrifter.tar.bz2. Licensed under **NLOD 2.0** (attribution required). **Distinct from Lovdata's compiled database**, which has database protection (HR-2019-1725-A). Not a Lovdata product name. |
| **Lovdata Stiftelsen** | The Lovdata foundation. Operates the paid database. NOT a data source for the project. |
| **Lovisa** | Domstoladministrasjonen's case management system. The intended primary source for court rulings. |
| **Domstoladministrasjonen (DA)** | The Norwegian Courts Administration. Primary-source authority for rulings. |
| **Brønnøysundregistrene (BRREG)** | The Brønnøysund Register Centre. Manages Enhetsregisteret. Built Kunnskapsmotoren (RDF graph prototype). UC5 pilot partner. |
| **Kunnskapsmotoren** | RDF-based knowledge engine prototype from BRREG (`veronahe.no/rdf/builder.html`). Reference architecture for the law graph (Part 03 §3.7). |
| **SSB** | Statistisk sentralbyrå — Statistics Norway. Source for layer 2 (consequence). |
| **Statistikkbanken** | SSB's open statistics database, accessible via PxWebApi v2. |
| **KOSTRA** | Municipality-economy reporting (kommuneøkonomi), published through SSB. In the charter this is consequence data under **Lag 2 – Konsekvens** (SSB statistics), not Layer 5 (Statsbudsjett / state budget). An earlier draft of this row called it a Layer 5 source; that placement was wrong. PR #22 (open, not merged) also places KOSTRA municipal figures with Lag 2, as per-kommune feedback, and is a hypothesis rather than a decision on main. |
| **Forarbeider** | Preparatory works (NOUs, propositions, recommendations). Free under åvl. §14. |
| **Felles datakatalog** | Norway's common data catalog at `data.norge.no`, managed by DigDir. |
| **Stortinget** | Norwegian Parliament. Has open API for preparatory works. |
| **Datatilsynet** | Norwegian Data Protection Authority. To be involved in DPIA. |
| **Personvernombud** | Data Protection Officer. |
| **NOU 2024:14 "Med lov skal data deles"** | The legal mandate for the new Datadelingsloven (data sharing law). |
| **Åndsverkloven (åvl.)** | Norwegian Copyright Act. §14 frees public legal texts. §24 protects databases. |
| **HR-2019-1725-A** | Supreme Court ruling: Lovdata vs. rettspraksis.no. Defines limits of database protection. |
| **Orden i eget hus** | DigDir's principle for information management in public sector ("Order in one's own house"). |

### International standards

| Standard | Definition | Use in project |
|----------|------------|----------------|
| **ELI** (European Legislation Identifier) | URI standard for legal documents in the EU | Identifies all legal nodes in the graph; enables EU-wide interoperability |
| **Akoma Ntoso** | OASIS XML standard for parliamentary, legislative, and judicial documents | Document structure standard for legal texts in the graph |
| **SKOS** (Simple Knowledge Organization System) | W3C standard for representing knowledge organization (concepts, taxonomies) | Foundation for SKOS-AP-NO |
| **SKOS-AP-NO** | Norwegian application profile of SKOS | Used for legal **concepts** in the graph |
| **CPSV** (Core Public Service Vocabulary) | EU standard for describing public services | Foundation for CPSV-AP-NO |
| **CPSV-AP-NO** | Norwegian application profile of CPSV | Used for connecting law graph to **public services** (UC5) |
| **DCAT** (Data Catalog Vocabulary) | W3C standard for describing datasets | Foundation for DCAT-AP-NO |
| **DCAT-AP-NO** | Norwegian application profile of DCAT | Used to describe the law graph **itself** as a dataset on data.norge.no |
| **EUR-Lex** | EU's legal information service | Source for EU directives, accessible via SPARQL |
| **CELLAR** | EUR-Lex's underlying RDF triplestore | Endpoint for SPARQL queries against EU law (UC3) |
| **CC0 / CC BY 4.0** | Creative Commons licenses | Candidate licenses for publishing the law graph as open data |
| **OIDC / SAML** | Authentication protocols | Used by Keycloak for SSO |

### Technical concepts

| Term | Definition |
|------|------------|
| **Knowledge graph** | A graph database where nodes are entities (laws, paragraphs, services) and edges are typed relationships (HJEMLER, HENVISER_TIL, etc.) |
| **Sui generis database protection** | Special protection for substantial investment in databases, separate from copyright. Basis for HR-2019-1725-A. |
| **NER** (Named Entity Recognition) | NLP technique to identify entities in text. Used both for reference extraction and for anonymization. |
| **NorBERT** | Norwegian BERT language model trained by Nasjonalbiblioteket. Used in NLP pipeline for NER. |
| **NorMistral** | Norwegian variant of the Mistral LLM. Recommended starting model (recommendation #5). |
| **vLLM** | High-efficiency inference engine for LLMs. Layer 2 component. |
| **Haystack** | Open-source RAG framework. Used in layer 2 for question-answering. |
| **RAG** (Retrieval-Augmented Generation) | Architecture where an LLM is grounded in retrieved documents, reducing hallucination |
| **MCP** (Model Context Protocol) | Anthropic's protocol for connecting LLMs to tools/data. Used for SSB integration (recommendation #10) and agent orchestration (UC4). |
| **Apache AGE** | PostgreSQL extension that adds graph database capabilities (Cypher queries). Layer 3 in the charter proposal. **Superseded:** PostgreSQL 17 + Oxigraph (preliminary, pending the benchmark rerun). See Current OGL decisions in Part 03. |
| **Qdrant** | Open-source vector database for semantic search. Layer 3 component. |
| **MinIO** | Open-source S3-compatible object storage. Layer 1 data lake. |
| **Apache Airflow** | Workflow orchestration platform. Layer 1 ingestion scheduler. |
| **Apache Kafka** | Distributed event streaming. Pipeline backbone in layer 2. |
| **k3s** | Lightweight Kubernetes distribution. Container orchestration in the data center. |
| **SHACL** (Shapes Constraint Language) | W3C standard for validating RDF graphs. The charter uses it for the quality-control agent (Part 06 §6.4). **Current decision:** pyshacl is the CI and publication gate, with the in-parser Python validator in the parse loop. See [Relationship to this repository](#relationship-to-this-repository). |
| **Temporal versioning** | Tracking what was true at a given point in time via valid_from / valid_to fields. The charter text puts these on every object. **Superseded:** a dual-track model (transaction time and valid time) with validity on the law node. See Current OGL decisions in Part 03. |
| **DPIA** (Data Protection Impact Assessment) | Required GDPR assessment for high-risk processing. Pilot dependency. |
| **PageRank** | Graph-centrality algorithm. UC4 uses PageRank-like algorithms to find legally "central" provisions. |
| **Tensor parallelism** | LLM-inference optimization that splits model across multiple GPUs. Used by vLLM. |

### Graph relation types (from Strategy Appendix A)

The strategy document specifies these relation types between nodes in the law graph:

| Relation | Example | Direction |
|----------|---------|-----------|
| **HJEMLER** (authorizes / has legal basis in) | Forskrift X → Lov Y § Z | Regulation → Law |
| **HENVISER_TIL** (refers to) | Lov A § 5 → Lov B § 12 | Law → Law |
| **TOLKER** (interprets) | HR-2021-1975-A → strl. § 271 | Ruling → Law |
| **FORARBEIDER_TIL** (preparatory work for) | Ot.prp.nr.75 → popplyl. | Preparatory work → Law |
| **IMPLEMENTERER** (implements) | popplyl. → GDPR art. 6 | Norwegian law → EU directive |
| **ENDRER** (amends) | Endringslov 2024 → fvl. § 28 | Law → Law |
| **OPPHEVER** (repeals) | New law → Old law | Law → Law |

> **Architect's note:** This relation taxonomy is the **semantic core** of the graph. It's small (7 relations), which is good for v1 — you can extend it later. Things to consider adding in v2: `SITERER` (cites without binding effect), `PRESUMPTION_OF` (legal presumption relations), `DEROGATES` (lex specialis), and explicit hierarchical relations beyond just structural containment. Don't add these to v1 — but design the schema so they can be added without migration.

### Architect's notes (for our future work)

- **The standards stack (ELI + SKOS-AP-NO + CPSV-AP-NO + DCAT-AP-NO + Akoma Ntoso) is genuinely well-chosen.** It's interoperable both upward (EU) and laterally (other Norwegian datasets). Defending this stack against pressure to use proprietary alternatives is one of the most important architecture jobs.
- **MCP is doing more work than it gets credit for in the strategy doc.** It's mentioned in two places (UC4 agents, Recommendation #10 SSB). It's actually the **integration backbone** for everything outside the graph — SSB, future budget data, future case management. Worth its own architecture deep-dive.
- **The relation types are in Norwegian** — fine for the v1 pilot but creates friction for international contribution (Part 08). Plan for English aliases in the schema (`AUTHORIZES`, `REFERENCES`, `INTERPRETS`, etc.) without removing the Norwegian primary terms.

---

## Part 11: Open questions

*Original file: `11_open_questions.md`. Topic keywords: gaps, risks, open questions, due diligence, things to validate. Source: synthesized analysis of the strategy document. **This is the architect's working list, not content from the source document.** Last updated after integrating the SDP paper (Bygstad & D'Silva 2018) and the BRREG instruction (NFD 2020).*

**11 — Open Questions, Gaps, and Things to Validate**

This part is **synthesized analysis** as architect, not direct content from the strategy document. These are the items to clarify or validate before committing to the pilot. Use it as a due-diligence checklist.

### Recently resolved (no longer open)

The following items from earlier versions have been resolved by the additional materials:
- ~~"What's actually in the BRREG instruction?"~~ → Resolved in Part 13. NFD instruction explicitly directs BRREG to prioritize cooperation with DigDir.
- ~~"What are the Drive documents in the collected material?"~~ → They are the Sovereign Digital Platform paper + slides, collected for the proposal. They are not issued or endorsed by Digdir. Conceptual framing now established in Part 12.
- Item **F2** below (Nordic coordination) is now better-informed: Bygstad & D'Silva already proposed a Nordic SDP federation in 2018. The question is no longer "should we?" but "when and how?"

### A. Legal gaps

| # | Question | Why it matters | Action |
|---|----------|----------------|--------|
| A1 | Is "Lovdata Open API" formally distinct from the protected database in HR-2019-1725-A? | The whole data strategy depends on this distinction. Strategy doc asserts it; we need legal confirmation. | External legal opinion (Recommendation #1) must address this explicitly |
| A2 | What's the exact terms-of-service of Lovdata Open API? | Even if free, ToS may restrict bulk download or commercial reuse | Read the ToS at API kickoff |
| A3 | Does the future Datadelingsloven (from NOU 2024:14) have specific provisions about legal data? | Could change the legal framework mid-pilot | Track legislative process; brief legal advisor |
| A4 | Anonymization standard for court rulings — what's the legal threshold? | Auto-anonymization with NER may not meet legal anonymization standards (k-anonymity, etc.) | Datatilsynet consultation in DPIA |
| A5 | Cross-border data: are EU citizens whose names appear in EUR-Lex covered by GDPR when their data is graph-linked to Norwegian sources? | UC3 may have GDPR exposure | Address in DPIA |

> **Editor's note:** The free consolidated laws and central regulations are licensed under NLOD 2.0, which requires attribution. Downloads: https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2 and https://api.lovdata.no/v1/publicData/get/gjeldende-sentrale-forskrifter.tar.bz2. Pack list: https://api.lovdata.no/v1/publicData/list. "Lovdata Open" in A1, A2 and B1 is this file's name for those datasets. NLOD 2.0 states the licence of the free texts. It does not close A1's question of how a court would draw the line against Lovdata's protected compilation (HR-2019-1725-A), and it does not close A2's terms-of-service question.

### B. Technical gaps

| # | Question | Why it matters | Action |
|---|----------|----------------|--------|
| B1 | What's the actual structure of Lovdata Open API output? Akoma Ntoso? Custom XML? Plain text? | Determines NLP pipeline complexity | Spike in week 1 |
| B2 | NorMistral — what version? What's the licensing model? Is it commercially-friendly? | Recommendation #5 names it but doesn't pin specifics | Verify before phase 1 |
| B3 | How is graph schema versioning handled when relations are added/changed? | Mentioned implicitly via temporal versioning, but schema evolution is different from data temporality | Design decision in phase 1 |
| B4 | Disaster recovery — what's the RTO/RPO for the law graph as a public dataset? | Public infrastructure expectation | Define before phase 4 |
| B5 | Federated identity — how do other government agencies authenticate against the graph? | Strategy uses Keycloak but doesn't address ID-porten / Maskinporten integration | Architecture decision |
| B6 | What's the strategy when an agent classifies a relation incorrectly? Human-in-the-loop? Confidence thresholds? | Direct trust/quality issue | Define in Part 06 §6.4 elaboration |
| B7 | How big does the graph actually get? Edges, nodes, growth rate? | Drives sizing of the graph store. The charter names Apache AGE; the current decision is PostgreSQL 17 + Oxigraph (preliminary, pending the benchmark rerun) | Pre-pilot estimation |

### C. Use case gaps

| # | Question | Why it matters | Action |
|---|----------|----------------|--------|
| C1 | UC6 (SSB linking) is referenced in Recommendation #10 and section 8, but isn't formally specified as a use case in section 5 | Inconsistency in source document | Confirm scope; either elevate to UC or downgrade to integration pattern |
| C2 | UC2 (municipalities) — which municipalities? Selection criteria? | Pilot rep & political balance matter | Decide in phase 1 |
| C3 | UC4 (regulatory simplification) — who is the human reviewer for AI-generated proposals? Department? Lovdata? An academic body? | Trust framework for the most controversial UC | Decide before phase 4 |
| C4 | UC5 (CPSV) — is the source of truth for "service ↔ legal basis" mappings the law graph or BRREG's existing tjenestekatalog? | Data ownership question | Negotiate with BRREG in phase 1 |
| C5 | Is there a UC for *citizens* directly? All five UCs are professional users. | A "citizen-facing UC" would dramatically increase political visibility — and risk | Decision deferred to post-pilot |

### D. Governance gaps

| # | Question | Why it matters | Action |
|---|----------|----------------|--------|
| D1 | Who certifies the graph (per Part 04 §4.2)? DNV is named as "or equivalent" — needs concrete proposal | Trust anchor for ministerial users | Phase 3 decision point |
| D2 | What is certified — data quality? governance processes? both? Against what standard? | Determines actual certification scope | Architecture workstream |
| D3 | Schema governance — who decides when new relation types are added? | Knowledge graphs typically fail in year 2 due to schema drift | Define governance body in phase 1 |
| D4 | What's the SLA model? If a ministry depends on the graph for casework and it's wrong/down, what's the recourse? | Public-sector accountability | Define before any operational use beyond pilot |
| D5 | Open data licensing — CC0 vs. CC BY 4.0 not chosen | Affects downstream reuse and attribution | Decide by month 3 |

### E. Project management gaps

| # | Question | Why it matters | Action |
|---|----------|----------------|--------|
| E1 | Total budget for the 12-month pilot is not stated | Hardware spec is given (~1M NOK). Team cost and external counsel are unbudgeted in the source document. The figure "5 FTE for 12 months ≈ 8–12M NOK" is the architect's unsourced estimate, not a figure from the source | Build full budget in phase 0 |
| E2 | Security accreditation timeline | Public-sector systems handling rulings need formal security approval — typically 3–6 months | Add as critical-path item |
| E3 | Transition from pilot to operations — where does the graph live after month 12? | Pilot success without operationalization plan = wasted investment | Define handover criteria by month 6 |
| E4 | Change management for end users (jurists, caseworkers) | Tools fail when users don't trust them — domain culture is conservative | User engagement workstream from phase 1 |
| E5 | Communications strategy — academic, ministerial, media | UC4 will get political attention. Without a comms plan, surprises will hurt the project | Plan before phase 3 |
| E6 | What's the explicit "no-go" criteria? Under what conditions does DigDir abandon the pilot? | Fail-fast hygiene | Define at kickoff |

### F. Strategic / framing gaps

| # | Question | Why it matters | Action |
|---|----------|----------------|--------|
| F1 | Is this a pilot, an MVP, or a research project? | Different framings imply different success criteria | Settle in charter |
| F2 | Nordic coordination — should Sweden, Denmark, Finland, Iceland be engaged from day 1? | Nordic legal traditions are similar; would multiply impact and de-risk Norwegian-only positioning. **Update:** Bygstad & D'Silva (2018) already proposed this as a Nordic SDP federation — see Part 12 (Nordic angle). | Engagement decision in phase 2 |
| F3 | EU positioning — should DigDir aim for the law graph to become an ELI reference implementation? | Would significantly strengthen Norway's voice in EU digital infrastructure debates | Strategic decision |
| F4 | Vendor lock-in via Anthropic? Recommendation #10 names a "Claude Skill" for SSB | Worth using, but architecture should not be Claude-specific. MCP is the abstraction. | Design constraint: use MCP as interface, not Claude SDK |
| F5 | Are there competing initiatives within other Norwegian directorates that should be aligned? | Internal duplication kills public-sector projects | Stakeholder mapping in phase 0 |

### G. New open questions surfaced by the SDP paper and the BRREG instruction

| # | Question | Why it matters | Action |
|---|----------|----------------|--------|
| G1 | Should we propose an "Innovation@Forvaltningstvilling" program, modeled on Altinn's 2009–2017 think-tank? | Closes the "weak" items in the O'Reilly assessment (design for participation, learn from hackers, encourage experimentation). Altinn's program ran 8 years and produced DSOP among other things. | Propose as addition to phase 4–5 |
| G2 | Who are the "platform visionaries" for the Forvaltningstvilling? | The Altinn pattern (Fossum/Longva/Hope as named senior champions) was politically durable. The Forvaltningstvilling needs an equivalent named trio. | Stakeholder mapping |
| G3 | Should DigDir engage Skatteetaten for tri-party UC5 work? | BRREG instruction names DigDir + Skatteetaten as priority partners. Skatteetaten was the original Altinn-driver. Tax law is high-volume legal domain. | Phase 1 stakeholder decision |
| G4 | Check leadership continuity at BRREG. | A change of director can change who is responsible for a partnership. | Confirm at kickoff |
| G5 | What's the sikkerhetsloven (Security Act) classification posture for BRREG data flows that would touch the Forvaltningstvilling? | BRREG handles potentially classified registers (beneficial ownership). Could affect UC5 data exchange architecture. | Early consultation with BRREG security |
| G6 | If a cooperation is agreed, should a later BRREG instruction record it as a formal mandate? | The instruction is the document that states tasks and responsibilities for cooperation between state bodies. | Decide whether any agreed cooperation needs a documented mandate |
| G7 | Is the current strategy positioning the Forvaltningstvilling clearly as "register-class infrastructure" vs. "legal tech tool"? | The SDP framing implies very different governance, funding, and stakeholder posture | Reframe in any next strategy revision |
| G8 | Plan for the inevitable public incident (Altinn had its 2011–2012 media storm) | Public-sector platforms always have one. Recovery posture matters more than prevention. | Comms/incident plan workstream |
| G9 | Is there a formal Crisis-Comms protocol if AI-generated outputs (UC4) are publicly contested? | UC4 is the highest political-risk use case. The Limits to Growth's reception in 1972 (massive controversy, strong critiques) is a historical analogue. | Comms plan + tech-transparency plan together |
| G10 | What is the Forvaltningstvilling's analogue of Altinn's "once-only principle"? | Identifying explicit architectural principles helps stakeholder communication and prevents scope drift | Charter definition |

### Suggested risk register format

When the team is ready to formalize this into a project risk register, organize by **probability × impact** and tag with **mitigation owner**. The top 5 by impact are likely:

1. **External legal opinion contradicts Recommendation #9 interpretation** → project blocked
2. **DA data sharing agreement delayed** → phase 2 slips, dominoes through phases 3–5
3. **Datatilsynet objects to NER-based anonymization in DPIA** → phase 2 redesign
4. **Schema governance not established** → 18-month decay, project loses coherence
5. **Political attention on UC4 before quality is proven** → reputational damage forces scope reduction

### Architect's note

This part is intentionally a working document. As work on the proposal continues, validate items here, close them out, and add new ones. These notes are Jan Eivind Danielsen's proposal and material collected for it. They are not issued or endorsed by Digdir. Convert this list into a proper RAID log (Risks/Assumptions/Issues/Dependencies) once a project formally kicks off.

---

## Part 12: Sovereign Digital Platform

*Original file: `12_sovereign_digital_platform.md`. Topic keywords: SDP, Altinn, Bygstad, D'Silva, sovereign digital platform, government as platform, ECIS 2018, authoritative registers, boundary resources, Nordic SDP. Source: Bygstad & D'Silva (2018), "The Sovereign Digital Platform - A Strategic Option for Societal Development", cited in the collected material as ECIS 2018, plus its slide version. Public slide deck: https://www.slideshare.net/slideshow/sovereign-digital-platform-a-foundation-for-building-ecosystems/110097418. No AIS eLibrary ECIS 2018 record of this paper was found (the Bygstad & Hanseth paper at https://aisel.aisnet.org/ecis2018_rp/74/ is a different work). A 2020 citation lists it as a short paper at the Platformization Workshop, Portsmouth (UK), 2018 (bibliography of https://doi.org/10.48090/ciki.v1i1.891). Relationship to the Forvaltningstvilling: HIGH — theoretical and historical framing.*

**12 — The Sovereign Digital Platform Concept (Bygstad & D'Silva, 2018)**

This is one of the most important conceptual references for the Forvaltningstvilling. It provides the **theoretical lens** for what the project is doing in the bigger picture — and it comes from one of the named UiO researchers (Bygstad, Dept. of Informatics) who is a likely advisor candidate.

*The paper's own definition is paraphrased here rather than quoted: a Sovereign Digital Platform (SDP) is a configuration of interdependent technology platforms together with authoritative registers, which jointly serve a sovereign state's objectives, including informed citizen participation and the stimulation of business innovation.*

### Core definition — the two operative concepts

- **Interdependent technology platforms** — not one monolithic system, but a configuration that orchestrates multiple platforms
- **Authoritative registers** — public registers (civil registry, business registry, cadastre) act as the **trust anchor** of the whole structure

### Why this matters for the Forvaltningstvilling

The Forvaltningstvilling **is** an SDP play. Specifically, the law graph is a new **authoritative register** — a machine-readable, certified-current register of Norwegian regulation — added to the existing SDP fabric (Folkeregister, Enhetsregister, matrikkel, etc.). When you frame it this way, several things click into place:

1. **Why DigDir's standards stack matters:** SKOS-AP-NO, CPSV-AP-NO, DCAT-AP-NO are the *boundary resources* that let the law graph interoperate with the rest of the SDP
2. **Why "build on what exists" is the right framing:** the SDP already exists in Norway (Altinn + registers). The Forvaltningstvilling extends it.
3. **Why the legal axis (HR-2019-1725-A, Åndsverkloven §14) is so important:** an SDP runs on *institutional trust*. A law graph built on questionable legal foundations would corrupt that trust for the whole platform.
4. **Why the governance model in Part 04 (open core + certification) is correct:** this is exactly how authoritative registers achieve trust at scale.

### The historical framing

The paper's slide deck opens with two slides that aren't in the academic paper but are rhetorically important:

| Year | Event | Why it matters |
|------|-------|----------------|
| **1086** | William the Conqueror commissions the **Domesday Book** — the first comprehensive register of land, people, and resources in England | First "authoritative register" as instrument of governance |
| **1274** | **Magnus Lagabøte** ("the Law-Mender") creates the **Landslov** — a unified Norwegian legal code | First systematic codification of Norwegian law |
| **2003** | **Altinn** launched | Norway's first true digital sovereign platform |

> **Architect's note:** This historical line is gold for executive briefings. The Forvaltningstvilling sits at the intersection of these two traditions — Domesday's register tradition and Lagabøte's codification tradition, now made machine-readable. It's not a tech project; it's the next step in 750+ years of governance infrastructure.

### The "platform visionaries"

The slide deck names three specific people who built the original SDP in Norway:

| Person | Institution | Role |
|--------|-------------|------|
| **Erik Fossum** | Brønnøysund Register Centre | Authoritative business register |
| **Svein Longva** (†) | Statistics Norway (SSB) | Authoritative statistical infrastructure |
| **Bjarne Hope** (†) | Norway Tax | Authoritative fiscal data |

> **Architect's note:** This trio is named explicitly in the slides, which is unusual for an academic paper. It signals that the Norwegian SDP is **fundamentally an institutional achievement**, not just a technical one. When mapping stakeholders for the Forvaltningstvilling, identify the equivalent "visionary trio" for *this* extension of the SDP. (One slot is presumably DigDir leadership; one is BRREG via UC5; the third is open — likely DA, Lovdata-as-partner, or a ministerial sponsor.)

### The three categories of actors an SDP orchestrates

```
              Citizens
                 |
                 |  (Trusted interactions, Service delivery,
                 |   Benefits and engagement)
                 |
  ┌─────────────────────────────┐
  │   Sovereign Digital         │
  │   Platform                  │
  └─────────────────────────────┘
       /                  \
      /                    \
Public Sector ─── Service Providers
Agencies        (private + third sector)
(Regulation     (Service delivery and
and compliance)  co-production)
```

Three interaction types:
- **Citizen Engagement** — proactive, data-driven, built on user-managed consent and the *once-only principle*
- **Cross-agency collaboration** — across federation levels (national/regional/municipal) and sectors, enabled by technical and semantic interoperability
- **Co-production in service delivery** — public, private, and third sector providers comply with regulation while co-producing services

The Forvaltningstvilling directly enables all three. UC1 and UC4 are about agency collaboration. UC2 is citizen engagement (via municipalities). UC5 is co-production (services + legal basis).

### The four platform types an SDP enables

A mature SDP isn't one platform — it's a "platform for platforms" generating four categories:

| Platform type | Purpose | Example anchor in Forvaltningstvilling |
|---------------|---------|----------------------------------------|
| **A) Governance platforms** | Enforce regulation, oversight, federation across state levels | The law graph itself + connections to ministries (UC1) |
| **B) Platforms for democratic arenas** | Social interaction, communication, participation | Open WebUI public access (UC2 expanded) — future |
| **C) Stimulation platforms** | Experimentation, incubation, data-enabled business | Open data on data.norge.no enabling third-party innovation (Recommendation #6) |
| **D) Sectorial platforms** | Domain-specific (finance, health, education, etc.) | UC5's CPSV connections into sectorial service catalogs |

> **Architect's note:** This four-quadrant model is a useful instrument for **scope conversations**. When stakeholders ask "should we also build X?", you can locate X in the model. The pilot's primary scope is quadrant A. UC5 reaches into D. Quadrants B and C are downstream phases — **explicitly out of scope for the 12-month pilot but enabled by it.**

### Altinn as empirical evidence — what worked

The paper's case study of Altinn (2003–2018) is the **success-pattern reference** for the Forvaltningstvilling. Key lessons:

| Altinn lesson | Forvaltningstvilling implication |
|---------------|----------------------------------|
| **Started simple, evolved** — Altinn I was just form-based reporting; Altinn II became a co-operation platform | Pilot phases 1–2 (laws and regulations only) before phases 3–5 — exactly right |
| **Built on national registers** — civil registry, legal entities (Enhetsregisteret), cadastre | The law graph adds a new authoritative register to this fabric |
| **Boundary resources matter** — APIs, REST, web services, service development toolset (TUL) | FastAPI + GraphQL + Open WebUI play the same role |
| **Innovation@Altinn was a deliberate program** — annual think-tank with academia, agencies, vendors, integrators (2009–2017) | The Forvaltningstvilling needs an equivalent: "Innovation@Forvaltningstvilling" or similar — *currently missing from the strategy document* |
| **The 2011–2012 media storm** (system crash on tax day; user-data leak) triggered improvement and increased policymaker awareness | Plan for an equivalent crisis. Public-sector platforms always have one. Build crisis communications and incident response into operating model from day 1. |
| **Net present value: 2.6 billion USD** (Flak & Solli-Sæther, 2013) | Provides a defensible benchmark for ROI conversations: SDP-class infrastructure is empirically valuable |
| **Once-only principle** — citizens/businesses provide info once, system shares appropriately | Architectural principle for the Forvaltningstvilling: legal data once authoritatively published, never re-keyed |
| **Long-term standardization is the secret** — shared metadata, semantic interoperability, organizational interoperability, adapting laws and regulations | Recommendation #8 (build on SKOS/CPSV/DCAT) is exactly this lesson |

### The Nordic angle (slide 16)

The slide deck includes a Nordic federation vision — a Sovereign Digital Platform can support transnational collaboration if federated appropriately — showing Norway's Altinn alongside Iceland's, Denmark's, Sweden's, and Finland's SDPs, federated through Nordic Council of Ministers cooperation, with a "Nordic access point for global interoperability."

> **Architect's note:** This validates the Nordic-coordination open question flagged in Part 11 (item F2). It's not just a smart move — Bygstad and D'Silva identified it as the natural endgame eight years ago. Norway's law graph being **ELI-compliant from day 1** is the technical precondition for Nordic federation.

### The Brown et al. Platform Assessment Framework

The paper applies the Brown et al. (2017) Platform Assessment Framework with three dimensions. For the Forvaltningstvilling, we should apply the same lens:

| Dimension | Description | Forvaltningstvilling assessment (proposed) |
|-----------|-------------|-------------------------------------------|
| **Organisational form** | Platform-ecosystem as collectively visualised organisational form | DigDir is the natural orchestrator; partnership model with BRREG, DA, ministries needs definition |
| **Market dynamic** | Commoditisation and shifting incentives for participation | Open data + open source means the market dynamic is in *complementary services* — legal-tech vendors, AI agents, analysis tools |
| **Architectural structure** | Modular interlinking processes, enabled by shared infrastructure | The 4-layer architecture (Part 03) plus boundary resources (FastAPI, GraphQL, MCP, Open WebUI) explicitly supports this |

Brown et al.'s argument: *all three dimensions* must align for a real "Government as a Platform" to emerge. The Forvaltningstvilling's pilot plan currently focuses heavily on architectural structure and is light on organisational-form and market-dynamic design. This is the gap to close in pilot scope reviews.

### O'Reilly's seven criteria — assessment for Forvaltningstvilling

O'Reilly (2011) defined seven criteria for "Government as a Platform." Bygstad & D'Silva applied them to Altinn. Here's how the Forvaltningstvilling stacks up at this design stage:

| Criterion | Forvaltningstvilling status |
|-----------|------------------------------|
| Openness and generativity | ✅ Strong — open source, open data, ELI-interoperable |
| Start simple, evolve | ✅ Strong — phasing in pilot plan (laws first, then rulings, then EEA) |
| Design for participation | ⚠️ Weak — currently designed *for* government users, not *with* citizen developers/contributors. UC2 partly addresses this. |
| Learn from your hackers | ⚠️ Weak — no third-party developer engagement model in the strategy doc |
| Use data mining for participation | ✅ UC4 (centrality analysis) and the SSB linking aim at this |
| Encourage experimentation | ⚠️ Weak — agentic working model is internal to the team, not a public experimentation arena |
| Lead by example | ✅ Strong — open source publication, open data on data.norge.no |

**Score: 4 strong, 3 weak.** The weak items cluster around **external participation**, which connects back to the missing "Innovation@Forvaltningstvilling" program.

### Architect's notes (for our future work)

- **This paper is the single most important conceptual anchor for the project.** It explains *why* the Forvaltningstvilling is more than a legal-tech tool — it's a register-class extension of Norway's existing SDP. Use this framing in all senior-stakeholder conversations.
- **Bygstad is at UiO Dept. of Informatics.** Combined with the named UiO-IOR researcher in Part 09, that's an obvious academic-advisory cluster: Informatics + Public Law. A formal advisory board with these two departments would be high-leverage and politically smart.
- **Innovation@Forvaltningstvilling — propose this as a concrete addition to the pilot.** Annual think-tank format, modeled directly on Altinn's 2009–2017 program: DigDir + universities + vendors + agencies + ministries. This addresses the "weak" items in the O'Reilly assessment and creates the institutional fabric needed beyond month 12.
- **The "platform visionaries" framing is strategically useful.** Naming a small number of senior figures as the public-facing sponsors of the Forvaltningstvilling — a Fossum/Longva/Hope-style trio for the 2020s — would replicate the pattern that worked for Altinn. Politically much more durable than positioning DigDir alone.
- **Watch the Nordic angle carefully.** Sweden has Skatteverket and Bolagsverket; Denmark has Virk.dk and CVR; Finland has Suomi.fi and the YTJ register. All are SDP-class infrastructures. A serious Nordic conversation about a federated law graph is technically credible and politically realistic — but only if Norway has a working pilot to point to. Phase 4 is the right time to start that conversation.
- **The Altinn 2011–2012 media-storm precedent is non-trivial.** Build a comms-and-incident plan that assumes a scaling-related public failure will happen at some point in years 2–3. The point isn't to prevent it (impossible); it's to recover with credibility intact.

---

## Part 13: Brønnøysundregistrene mandate

*Original file: `13_brreg_mandate.md`. Topic keywords: brønnøysundregistrene, BRREG, instruks, mandate, NFD, Enhetsregisteret, partnership, UC5. Source: Instruks til Brønnøysundregistrene, fastsatt av Nærings- og fiskeridepartementet 10.12.2020 (effective 1.1.2021). Relationship to the Forvaltningstvilling: direct — defines BRREG's mandate, which gates the UC5 partnership.*

**13 — Brønnøysundregistrene's Formal Mandate (NFD Instruction, 2020)**

This is the formal **instruction document** governing Brønnøysundregistrene (BRREG). Important because **UC5 (CPSV linking)** names BRREG as pilot partner, and any cooperation must fit within BRREG's instruction.

### What this document is

- **Issued by:** Nærings- og fiskeridepartementet (NFD) — Ministry of Trade, Industry and Fisheries
- **Date:** 10 December 2020
- **Effective:** 1 January 2021
- **Authority:** §3 of *reglement for økonomistyring i staten* (state financial management regulation)
- **Replaces:** Earlier head instruction of 30 June 2014
- **Purpose:** Defines authority and responsibility distribution between NFD and BRREG; sets long-term requirements for systems, routines, and governance processes beyond what's already in the regulation

> **Architect's note:** This is a **standard etatsstyring instruction** — every Norwegian directorate has one. What matters for the Forvaltningstvilling project is *what's specifically in BRREG's mandate that touches the law graph*.

### BRREG's societal mandate (samfunnsoppdrag) — the key clause

The instruction (a public document, linked in Part 09) states BRREG's core mission in terms that can be summarised as follows: BRREG shall contribute to value creation by being a national register operator and data source, and shall manage register data so that business, the voluntary sector, citizens and the public sector get trust, order and overview.

Three points stand out for the Forvaltningstvilling:

1. **"National register operator"** — this is the SDP language from Part 12. BRREG is institutionally chartered as one of Norway's authoritative register operators. This is exactly the role the law graph needs to integrate with.
2. **"Trust, order, and overview"** — these are SDP trust-fabric values. The Forvaltningstvilling shares them, which makes BRREG a natural cultural fit for partnership.
3. **"Data source"** — explicitly chartered as a data source, not just a register. This anticipates the kind of programmatic access (APIs, semantic data) the law graph needs to consume from BRREG (org-data, Enhetsregisteret) and potentially feed back into (legal basis annotations on services).

### Enhetsregisteret as a national common component

The instruction explicitly designates **Enhetsregisteret** (the Central Register of Legal Entities) as a **"nasjonal felleskomponent"** — a national common component. BRREG is required to develop and arrange for it to fulfill its function as the **base register for all juridical subjects in Norway**.

> **Architect's note:** This matters because:
> - The law graph will reference legal subjects (ministries, directorates, municipalities, regulated entities) — Enhetsregisteret is the canonical source
> - The "felleskomponent" designation gives this register a privileged status — DigDir's Felles datakatalog explicitly federates from common components
> - For UC5 (services + legal basis), BRREG-as-register-of-orgs and BRREG-as-CPSV-builder are two different roles; the instruction treats both as core mission

### The legal portfolio BRREG manages

The instruction lists the laws and regulations central to BRREG's authority. This is the **scope of BRREG's "Layer 1 register graph"** — useful for Forvaltningstvilling because:

| Law/Regulation | Relevance for the law graph |
|----------------|------------------------------|
| Lov om Enhetsregisteret (1994) ch. 2 | Source of org-entity nodes |
| Lov om registrering av foretak (1985) ch. II | Foretaksregisteret |
| Lov om registrering av frivillig virksomhet (2007) §§3–4 | Voluntary sector register |
| Lov om visse forhold vedrørende de politiske partiene (2005) ch. 2 | Political party register |
| Lov om årsregnskap (1998) ch. 8 | Annual accounts |
| Lov om gjeldsforhandling og konkurs (1984) ch. XIX | Bankruptcy |
| Lov om tinglysning (1935) ch. 4 | Land registration |
| Lov om ekteskap (1991) ch. 11 | Marriage register |
| Lov om Oppgaveregisteret (1997) §§4, 5 | Reporting register |
| Lov om kontroll med markedsføring og avtalevilkår (2009) §12 | Marketing control |
| Lov om akvakultur (2005) ch. V | Aquaculture |
| Lov om frivillig og tvungen gjeldsordning for privatpersoner (1992) ch. 7 | Personal debt arrangement |
| **Lov om register over reelle rettighetshavere (2019)** | **Beneficial ownership register — high-interest data for AML/transparency** |
| Lov om trudomssamfunn og ymist anna (1970) ch. II | Religious communities register |
| Lov om offentlig støtte (1994) §2a | State aid |
| Various forskrifter (hunting, alternative medicine, municipal reporting, marketing reservation) | Specialty registers |

> **Architect's note:** This list is concretely useful — it tells us the **legal "neighborhood"** the Forvaltningstvilling enters when integrating with BRREG. The law graph will cross-reference many of these laws. Several deserve special attention:
> - **Reelle rettighetshavere** (beneficial ownership, 2019) — politically sensitive area, high-value for transparency use cases
> - **Tinglysning** (land registration) — connects to cadastre, opens layer-3-ish service connections (real estate transactions)
> - **Ekteskap** (marriage register) — personal data sensitive, GDPR implications

### Cooperation requirements relevant to the Forvaltningstvilling

The instruction explicitly addresses BRREG's collaboration obligations. In summary: BRREG shall contribute to simplification in Norwegian public administration by initiating, coordinating and following up simplification measures, and shall arrange its activity to contribute to the government's objective of **one public digital sector** ("én digital offentlig sektor"). It singles out BRREG's cooperation with **Digitaliseringsdirektoratet and Skatteetaten** as especially important.

> **Architect's note:** This is a **direct mandate for BRREG–DigDir cooperation**. It's not optional — NFD has instructed BRREG to prioritize this relationship. For UC5 partnership, this is a powerful reference: DigDir isn't asking for cooperation on a side-project; it's invoking BRREG's instruction.

The instruction also requires that BRREG's cooperation agreements with other state bodies must specify *work tasks, preconditions, and responsibility clarifications*. So the UC5 partnership should be formalized as a written cooperation agreement that meets this requirement — not just a verbal MOU.

### Internal control and information security requirements

The instruction sets requirements that affect how BRREG can contribute data to the Forvaltningstvilling:

- BRREG must have *good control of information security*, including correct and secure collection, storage, and dissemination of data
- This covers ICT security, physical protection, personnel security, privacy, and the Security Act (sikkerhetsloven)
- Standards: *Nasjonal strategi for digital sikkerhet* and recognized information security standards
- BRREG must conduct **risk assessments** as integrated part of governance

> **Architect's note:** Practical implication for UC5: any data exchange between BRREG and the Forvaltningstvilling must satisfy BRREG's information security regime. Likely requires:
> - Formal data processing agreement
> - Risk assessment from BRREG side covering the Forvaltningstvilling integration
> - Possibly classification review under sikkerhetsloven, depending on data scope
> - Compliance with whatever BRREG's chosen information-security standard is (likely ISO 27001 or equivalent)

### What this instruction does NOT cover (gaps for partnership)

The instruction is a **governance document**, not a technical or operational specification. It does not mention:

- BRREG's specific data architecture choices (RDF, knowledge graphs, etc.) — Kunnskapsmotoren is BRREG-developer-initiative-level, not instruction-level
- Open source publication of BRREG-developed software
- Cross-border data sharing
- AI/agentic processing of register data

This means BRREG's appetite for the Forvaltningstvilling partnership comes from operational and cultural factors *below* the instruction level. The instruction enables cooperation with DigDir but doesn't compel any specific technical direction. **UC5 partnership requires both a formal agreement (instruction-level) AND alignment with BRREG's actual technical and cultural posture (operational-level).**

### The director's role

BRREG is led by a director appointed by NFD on a six-year term, with possible extension. Check leadership continuity.

### Architect's notes (for our future work)

- **The mandate ENABLES the partnership but doesn't fund it.** BRREG must operate within its annual budget allocations from NFD (tildelingsbrev). Any significant BRREG investment in UC5 needs to either fit existing tildelingsbrev priorities or be added — which means NFD-level engagement, not just BRREG-level.
- **The "one public digital sector" language is strategically useful.** Use it when building the case for the partnership: NFD's instruction to BRREG explicitly invokes this national objective, and the Forvaltningstvilling is a clear instance of it.
- **Sikkerhetsloven implications need a closer look.** BRREG handles registers (beneficial ownership, marriage, etc.) that may have classification implications. Get clarity early on whether any UC5 data flows touch sikkerhetsloven thresholds.
- **The instruction names DigDir and Skatteetaten as priority partners.** Skatteetaten is also a likely Forvaltningstvilling stakeholder (tax law is a high-volume legal domain, and Skatteetaten was the original Altinn-driver). The instruction's pairing of DigDir + Skatteetaten as BRREG priorities suggests a **tri-party conversation** (DigDir + BRREG + Skatteetaten) might be more productive than bilateral.
- **The 2020 instruction replaces a 2014 hovedinstruks.** Any cooperation that is agreed should have a documented, auditable mandate.
- **Riksrevisjonen receives a copy of the instruction.** Compliance with the instruction is therefore auditable. Cooperation should rest on a documented, auditable mandate.

---
## Part 14: Reference library and project files

This part indexes the files and link lists stored alongside the project docs. The third-party documents are **summarised in our own words with citations**, not reproduced. Each belongs to its authors and carries its own licence (several are CC BY-NC-SA 4.0, which does not mix with this repo's Apache-2.0 licence). Read the originals for detail.

### 14.1 Source charter (already in this repo)

**`Lovgraf_Norge_Digdir_Strategi.pdf`** — 15 pages, April 2026, labelled an open working document ("Åpent arbeidsdokument"). It is the source of Parts 01–11. Already committed at the repo root with [`Lovgraf_Norge_Digdir_Strategi.NOTE.md`](../../Lovgraf_Norge_Digdir_Strategi.NOTE.md), which states that it is a proposal to Digdir and is not issued or endorsed by Digdir. Not duplicated here.

### 14.2 Link list collected for the proposal

Jan Eivind Danielsen collected 11 links for the proposal. They are his material, not issued or endorsed by Digdir. They are annotated in Part 09; in short:

| # | Resource | Where annotated |
|---|----------|-----------------|
| 1 | rebootdemocracy.ai — computational law and AI in government (blog) | Part 09 §1 |
| 2 | Regjeringen.no — Instruks for Brønnøysundregistrene (NFD, 2020) | Part 09 §2, Part 13 |
| 3 | github.com/altinn | Part 09 §3 |
| 4 | Sovereign Digital Platform paper (Bygstad & D'Silva, ECIS 2018) — private Drive link, omitted | Part 09 §4, Part 12 |
| 5 | Sovereign Digital Platform slide deck — private Drive link, omitted | Part 09 §5, Part 12 |
| 6 | rulemapping.org | Part 09 §6 |
| 7 | api.lovdata.no (Lovdata Open API) | Part 09 §7 |
| 8 | leximpact.an.fr (French National Assembly) | Part 09 §8 |
| 9 | "Limits 2018" companion to *The Limits to Growth* (Andrew Ford) | Part 09 §9 |
| 10 | UiO Faculty of Law researcher profile (Jørn Sunde) | Part 09 §10 |
| 11 | UiO conference "Rett fram — morgendagens infrastruktur" (2025) | Part 09 §11 |

### 14.3 Project PDF files — summaries

#### Global governance of AI — policy brief (IE CGC)

- **File:** `CGCpolicybrief_GlobalGovernanceofAI_Final.pdf`
- **Author / date:** Paula Borges Liébana, IE Center for the Governance of Change, May 2024
- **Licence:** CC BY-NC-SA 4.0
- **Summary:** A policy brief on how AI should be governed globally. It looks at the role of the D9+ group of digitally advanced countries and at the EU AI Act as a reference point, and argues for coordinated international action rather than fragmented national rules.
- **Why it matters here:** Context for positioning a Norwegian, open, sovereign approach (Part 08) within the international AI-governance debate.

#### AI4Democracy — AI for policymaking (two identical copies)

- **Files:** `AI4Democracy 1  AI for policymaking.pdf` and `AI4Democracy 1  AI for policymaking 1.pdf` (the two files are identical copies; one entry here)
- **Authors / date:** Turan & McKenzie, June 2024
- **Licence:** CC BY-NC-SA
- **Summary:** Looks at how AI can support policymaking and public deliberation, with a focus on the Talk to the City tool. Three case studies: the Taiwan AI Assembly, Silent Cry / Heal Michigan, and the Mina Foundation DAO.
- **Why it matters here:** Practical examples of AI-assisted consultation, relevant to the "open UI for proposals, evidence, and critique" part of the Open Governance Lab vision.

#### AI4D Paper 2 — Depolarizing and moderating social media with AI

- **File:** `AI4D Paper 2 Depolarizing and Moderating Social Media with AI.pdf`
- **Author / date:** Ramaciotti, July 2024
- **Licence:** CC BY-NC-SA 4.0 (stated in the paper). Source: https://static.ie.edu/CGC/AI4D%20Paper%202%20Depolarizing%20and%20Moderating%20Social%20Media%20with%20AI.pdf
- **Summary:** Examines how AI can reduce polarization and support moderation on social platforms. Central idea: representing users and content in "representation spaces" so that the effects of recommender and moderation systems can be measured and steered.
- **Why it matters here:** Background for any future democratic-arena platform (Part 12, quadrant B).
- **Note:** Summarised from the opening and closing sections only.

#### AI4D Paper 3 — AI tools to enhance legislative engagement

- **File:** `AI4D Paper 3 Applications of Artificial Intelligence Tools to Engance Legislative Engagement.pdf`
- **Authors / date:** Combaz, Mas, Sanders, Victor, September 2024
- **Licence:** CC BY-NC-SA 4.0 (stated in the paper). Source: https://nsanders.me/assets/papers/2024-ai_legislative_engagement.pdf
- **Summary:** Reviews AI tools that help legislatures and citizens engage with each other, including Make.org's Panoramic and the MAPLE tool.
- **Why it matters here:** Related practice for UC1/UC2-style legislative support.
- **Note:** Summarised from the opening and closing sections only.

#### AI4D Paper 4 — Enabling secure democratic ecosystems

- **File:** `AI4D Paper 4 Enabling Secure Democratic Ecosystems.pdf`
- **Authors / date:** Dwyer & Radu, October 2024
- **Licence:** CC BY-NC-SA 4.0 (stated in the paper). Source: https://static.ie.edu/CGC/AI4D%20Paper%204%20Enabling%20Secure%20Democratic%20Ecosystems.pdf
- **Summary:** Discusses security and trust in digital democratic infrastructure, with case examples from India and the United States.
- **Why it matters here:** Security and trust framing for register-class infrastructure (Part 12, Part 13).

#### AI4D Final Report — Democracy Reloaded

- **File:** `AI4D Final Report Democracy Reloaded.pdf`
- **Author / date:** Primavera de Filippi, January 2025
- **Licence:** CC BY-NC-SA 4.0 (stated in the report). Source: https://static.ie.edu/CGC/AI4D%20Final%20Report%20Democracy%20Reloaded.pdf
- **Summary:** The synthesis report of the AI4Democracy series, drawing together the individual papers into overall findings and recommendations on AI for democratic processes.
- **Why it matters here:** The best single entry point to the AI4D series.

#### Geneva Accord — Global Intelligence Commons (Dugnad)

- **File:** `Geneva_Accord_Global_Intelligence_Commons_Dugnad.pdf`
- **Licence:** not stated in source. No public copy of this draft was found, so the licence could not be confirmed. (The 2003 Israeli–Palestinian Geneva Accord is a different document.)
- **Form:** Two-page conceptual draft of a UN-style accord
- **Summary:** Proposes a shared "intelligence commons" through distributed pre-training across a mesh of contributors (the "Dugnad" mesh, after the Norwegian word for communal voluntary work). Sets out five articles and a trust mechanism called UNIT-AI.
- **Why it matters here:** Aligns with the open, commons-oriented thinking behind Open Governance Lab. It is a concept paper, not an adopted agreement.

### 14.4 Teknologirådet — Teknotrender for Stortinget 2026

- **Doc name in project:** `Teknologirådet Stortinget`
- **Source / date:** Teknologirådet (the Norwegian Board of Technology), January 2026, in Norwegian
- **Source URL:** https://teknologiradet.no/publication/teknotrender-for-stortinget-2026/
- **Licence:** not stated on the publisher page. The report is copyrighted; this file does not reproduce it.
- **Summary:** A technology-trends report prepared for members of the Storting. It covers six areas: space, autonomous drones, AI chatbots as companions, mega-batteries, critical minerals, and "boblere".
- **Editor's note:** The publisher page dated 26 January 2026 lists five trends (space, autonomous drones, AI chatbots, mega-batteries, and critical minerals). It does not name a sixth item, "boblere". The sentence above is the export's summary and is kept.
- **Why it matters here:** Gives the policy backdrop that parliamentarians are reading, which helps when framing the Forvaltningstvilling for political audiences.
- **Not reproduced:** The report is copyrighted. Read it at https://teknologiradet.no/publication/teknotrender-for-stortinget-2026/.

---

*End of notes.*
