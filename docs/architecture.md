# Open Governance Lab — Architecture

Open Governance Lab (OGL) builds on the *Norsk Forvaltningstvilling* charter
proposal (`Lovgraf_Norge_Digdir_Strategi.pdf`). That PDF is a **proposal to
Digitaliseringsdirektoratet (Digdir)**, prepared as a basis for a pilot
decision; it is **not** issued or endorsed by Digdir. See
[`Lovgraf_Norge_Digdir_Strategi.NOTE.md`](../Lovgraf_Norge_Digdir_Strategi.NOTE.md).
It is where the five layers and the pilot roadmap below come from. What we build
today is described in [the next section](#what-runs-today-and-why-it-is-built-this-way). This repository adds an **agentic core** (Outcome Accounts,
Decision Records) on top of that proposed stack; the agentic core is **not** one
of the proposal’s five layers.

`law_graph_agent` remains **structure-only**: no policy interpretation and no
optimization (Phase 1 data contract below).

## What runs today, and why it is built this way

Written on 26 December 2026 at the owner's request. The portal says the same in
Norwegian, for readers who are not developers: the view `#slik-er-det-bygget`
(`site/portal/src/built.js`). What changes here changes there.

Open data goes in, Python connects laws, services, people and money, and out
comes a website of finished files.

**This section is what holds.** The sections after it began as a comparison with
the architecture sketched in the proposal to Digdir. That sketch is background:
it does not bind what we build, and new choices need no comparison with it (the
owner, 26 December 2026).

| Part | In use today | Where it is decided |
| --- | --- | --- |
| Sources | One small connector per publisher (`core/connectors/`), plus Lovdata's open packs | `scripts/netlify_build.sh` |
| Reading and connecting | Python | below |
| AI text | Written before the build, given to it as an input file and marked. Nothing in the build or the portal calls a model | `AGENTS.md`, rule 4 |
| Checks | Hard checks in the build. When one fails, the earlier site stays up | ADR 0002 |
| Database | One SQLite file per build, made once and then only read | [ADR 0002](adr/0002-builds-read-only-database-and-read-api.md) |
| Website | Plain HTML, JavaScript and JSON files on a static host | [ADR 0003](adr/0003-static-export-for-hosts-without-a-server.md) |
| On a server while someone reads | Only small functions in `netlify/functions/`, such as the one that receives a reader's report. What they keep is said in the privacy statement (`#personvern`) | issue #131 |
| **Not in use yet** | PostgreSQL and Oxigraph | below |

### Why Python

The task is to read, connect and check open data, and Python suits that well. We
chose the simplest thing that works, and we know what comes next when we outgrow
it.

- **Is it a usual choice?** Yes. 58 percent use Python in [Stack Overflow's
  developer survey for 2026](https://stackoverflow.blog/2026/10/06/the-results-of-the-2026-developer-survey-are-here/),
  and GitHub calls it [dominant in AI and data science](https://github.blog/news-insights/octoverse/octoverse-a-new-developer-joins-github-every-second-as-ai-leads-typescript-to-1/).
  It also runs large services: Instagram's engineers described [a Django
  application serving a billion users a month](https://pycon-archive.python.org/2019/schedule/presentation/372) in 2019.
- **Is everything Python?** No. Python joins the parts. Much of the heavy work is
  done by fast tools written in C, such as SQLite and the XML reader (lxml).
  What the reader sees in the browser is JavaScript.
- **Is it fast?** Python is slower than many other languages. It matters little
  here, because the work is done before anyone visits. Reading 754 laws took
  about 4.6 seconds (18 December 2026). The four production builds on Netlify
  between 10:05 and 11:46 UTC on 26 December 2026 took 10 to 12 minutes each.
- **Does it scale?** Finished files are easy to serve to many readers at once. No
  load test has been run. The design does not suit sign-in, case handling or
  data that changes every second.
- **Is it cheap?** The tools are free and there is no database server to run. What
  costs money is hosting, builds and the AI that writes the code.
- **One language** also makes it easier for people and AI agents to contribute,
  and for [other countries](adopt/README.md) to copy.

**What can fairly be criticised:** the code is young, AI wrote most of it, and we
know of no independent review. The answer is open code, more than 7,000
automatic tests, and a separate QA that tests every change before it is merged.

### When we need PostgreSQL

SQLite is enough as long as the database is only read. The number of readers is
not the reason to move; [one writer at a time](https://www.sqlite.org/whentouse.html)
is. PostgreSQL is needed when the portal has to keep what several people write:

- professionals approve or correct what AI has proposed, and the answers are stored
  (review decisions, ADR 0002);
- simulation runs are stored, to be compared and opened again (ADR 0002);
- the history is kept, so that one can ask what the law said on a day, and what
  we knew then (the bitemporal model, note 3 below).

**Why PostgreSQL:** it is open and free, it answered every query in our test in
under 0.3 seconds, and it speaks SQL as SQLite does, so much of the code can be
kept.

### When we need Oxigraph

Oxigraph is needed when others are to ask their own questions of the law graph
from their own systems, or join it directly to open data from Norway and the EU.

**Why Oxigraph:** it uses the open standards RDF and SPARQL, as
[data.norge.no](https://data.norge.no/nb/sparql) and the [Publications Office of
the EU](https://publications.europa.eu/webapi/rdf/sparql) do, and it is open and
free. **Why not Oxigraph alone:** [its developers say](https://github.com/oxigraph/oxigraph)
that it is in heavy development and that query evaluation has not been optimized
yet. PostgreSQL therefore keeps the data, and Oxigraph holds a copy to query. The
test of both is in decision note 2 below.

## Decisions

- [ADR 0001 — National core vs tenant configuration model for kommune deployment](adr/0001-national-core-vs-tenant-configuration.md) — **proposed hypothesis** (2026-12-18), not a settled decision. How kommune deployment sits on the five charter layers: one shared national core, a thin per-tenant configuration layer (not a database per kommune), and a simulation plane. This ADR does not change the charter.

## Five-layer stack (charter proposal)

Proposal frontpage / summary (Lag 1–5) and pilot scope (pages describing the
12-month pilot that builds layers 1–2 and prepares layer 3):

| Layer | Charter name | Role |
| --- | --- | --- |
| **Lag 1 – Regelverk** | Legal knowledge graph | Statutes, regulations, preparatory works, and judgments as a machine-readable graph with temporal versions (“what applied when?”), linked to EU/EEA law via **ELI**. |
| **Lag 2 – Konsekvens** | Statistics linked to law | SSB’s Statistikkbank linked to the law graph so government can see **who** and **how many** are affected (population, industry, geography, economy)—not only which rules change. |
| **Lag 3 – Tjenester** | Services ↔ lovhjemler | Public services linked to their statutory authorities via **CPSV-AP-NO**. When a law changes, services that may need update are flagged. |
| **Lag 4 – Saksbehandling** | *(future)* | Case-handling systems joined to the twin so rule changes can be traced from Parliament to the caseworker UI. |
| **Lag 5 – Statsbudsjett** | *(future)* | Budget data joined so impact analysis can include fiscal effects. |

**Use cases, not layers:** elderly-care demand (e.g. SSB table **14746**) and
*velferdsteknologi* sit under **Lag 2 – Konsekvens** as consequence/statistics
use cases. There is no separate “mitigation layer” in the proposal.

### Agentic core (repository addition)

Outcome Accounts and Decision Records are **this repository’s addition** on top
of the proposal’s five layers. They consume layer outputs; they are not
numbered as Lag 1–5.

## Charter-proposal pilot → OGL phases

The proposal’s 12-month pilot **builds Lag 1 and Lag 2** and **prepares Lag 3**
(tjenester / CPSV). Mapping:

| OGL phase | Charter alignment |
| --- | --- |
| **Phase 1** (this work) | **Lag 1 – Regelverk**: foundational `law_graph_agent` (structure, conditions, Vedlegg A references). |
| **Phase 2** | **Lag 2 – Konsekvens**: link provisions to relevant SSB tables, starting with **14746** (elderly care / related municipal demand). |
| **Phase 3** | **Prepare Lag 3**: CPSV-AP-NO service join to lovhjemler (flag services when law changes). |

Lag 4 and Lag 5 remain future work beyond the pilot in the proposal.

## Shared law graph (Phase 1 / Lag 1)

- **Legal nodes:** law, chapter, section (`paragraf`), paragraph (`ledd` / `avsnitt`), condition, reference.
- **Vedlegg A edges** (proposal appendix): `HJEMLER`, `HENVISER_TIL`, `TOLKER`, `FORARBEIDER_TIL`, `IMPLEMENTERER`, `ENDRER`, `OPPHEVER`. `HJEMMEL_IN_TEXT` is the project's own addition: "hjemmel i" in running text, mostly a mention and never read as a basis (issue #174).
- **ELI:** required on every law node as canonical `https://lovdata.no/eli/…` (from Lovdata `dd.eli`).
- **Temporal fields:** `valid_from` / `valid_to` (proposal §3.4: *gyldig_fra* / *gyldig_til*) on the **law** node only when unambiguous; `date_in_force_raw` keeps the verbatim header. Other nodes stay `null` unless a section-level amendment date is parsed. Never invent dates.
- **Phase 1 scope:** structure, conditions, and references only. **No** policy interpretation. **No** optimization.

### Legal boundary

- **Åndsverkloven § 14** — public statutes/regulations/decisions excluded from copyright protection for reuse of the text itself.
- **Åndsverkloven § 24** and **HR-2019-1725-A** (proposal §2) — Lovdata’s curated database arrangement remains protected; build from lawful NLOD distributions and own structuring work.

## Decision note — proposed stack vs evidence-based refinements

**Proposed stack (architecture §3 in the PDF):** Apache **Airflow** + **MinIO**
(intake), NLP / local LLM pipeline, **Apache AGE** (+ PostgreSQL temporal
versioning, **Qdrant**), API/UI, and **SHACL** for quality assurance.

**Phase 1 decision (this repository):** a **Python parser** that emits validated
**JSON** graphs (`schema.yaml`) as an offline, testable stepping stone.

The following refinements improve on the proposal where Dec 18 measurements on
real Lovdata / FDK / SSB data justify a sharper design. Each change is framed as
an **upgrade** of the charter path, not a retreat from it.

### 1. Reference extraction — deterministic first, LLM where links are missing

**Improvement:** make Lovdata’s own structured links and Norwegian citation
grammar the primary extractor. Across laws **and** regulations the NLOD
distributions carry **122,500+** structured links; the **laws** pack alone has
**29,754** unique links. Across **754** laws, **~151** hard unlinked prose
citations remain after grammar (that figure **excludes** the **~28,229**
unlinked section mentions the citation grammar already resolves). That raises
precision and replayability for Lag 1 far beyond a general NLP pass.

**Local LLM retained** for the residual hard cases the grammar cannot close:
EU/EEA links, anaphora, forarbeider, court decisions, and RAG over preparatory
works — i.e. the charter’s language/NLP ambition, aimed at the thin unlinked
tail.

### 2. Graph store — PostgreSQL 17 bitemporal SoT + Oxigraph RDF projection

**Improvement:** use **PostgreSQL 17** as the bitemporal source of truth and
**Oxigraph** as the RDF/SPARQL read projection, instead of **Apache AGE** as the
query engine. This is the working decision. A corpus benchmark on pinned images
(19 Dec 2026) is consistent with it; what it shows and does not show is below.

The Phase 1B suite (`core/agents/law_graph_agent/benchmarks/`) loads one
structure-only graph into PostgreSQL 17 (plain tables + recursive CTE),
Oxigraph (pyoxigraph) and Apache AGE, and checks that the engines return the
same answers. The corpus run used the combined gjeldende-lover +
sentrale-forskrifter graph as built on 19 December 2026 (**620,839** nodes / **668,193** edges; the build has since
stopped mixing the two language files of the Constitution and gives 620,837 / 668,180), images
`postgres:17` (server 17.12) and `apache/age:release_PG17_1.7.0`, one warm-up
and seven timed runs per query. The figures are in
`benchmarks/results/corpus_benchmark_results.json`, with raw timings.

All three engines completed, and Oxigraph and AGE returned the same answers as
the SQL baseline on all four queries. The corpus query set has no gold
answers, so agreement with SQL is the only parity check.

| | PostgreSQL 17 | Oxigraph | Apache AGE 1.7 |
| --- | --- | --- | --- |
| Load | 31.5 s | 9.5 s | 9.7 s |
| Forskrifter on one section (17 rows) | 0.5 ms | 0.2 ms | 97 ms |
| Forskrifter on one law (41 rows) | 1.0 ms | 46.8 s | 61.8 min |
| Transitive `ENDRER` (3 rows) | 0.2 ms | 23 ms | 699 ms |
| `HENVISER_TIL` fan-in (97 rows) | 265 ms | 532 ms | 743 ms |

Query times are medians of seven runs.

What this shows: with the queries as written in `queries_corpus.json`,
PostgreSQL answered every query in under 0.3 s, and AGE took about an hour per
run on one of them. The whole AGE run took over eight hours.

What it does not show:

- **It is one machine, one run, four queries.** Nothing was repeated on other
  hardware.
- **The SPARQL and Cypher queries were not tuned.** The slow figures for
  "forskrifter on one law" measure those query texts, not the best either
  engine can do. No indexes were added to AGE beyond what the loader creates.
- **AGE's first timed run of the first query took 60 minutes** and the next six
  under a second (raw timings in the file). The median hides that.
- **The images are pinned by tag, not by digest.** On the machine that ran it
  the tags resolved to `postgres@sha256:2c8b5bd9…a49` and
  `apache/age@sha256:92a5d223…0a8`, read after the run; the results file does
  not record them.
- An earlier results file (`dd346f6`) reported 85,711 resolved reference edges
  where the current graph has 85,697. The difference of 14 is not explained
  (issue #37).

Oxigraph speaks the same **RDF/SPARQL** stack as Digdir FDK and EUR-Lex, so
Lag 1 joins cleanly to national and European linked-data consumers.

### 3. Temporal — dual-track bitemporal model

**Improvement:** keep ELI at **100%** on law nodes (canonical
`https://lovdata.no/eli/…`). Of **754** law headers: **516** are a pure single
ISO `dateInForce`, **187** are multi-date or prose, **24** are non-ISO (e.g.
“Kongen bestemmer”), and **24** are missing. Phase 1 stores the verbatim header
as `date_in_force_raw` on the law node and sets ISO `valid_from` **only** for an
unambiguous single date (never invent; never copy the law date onto later-added
sections). `gyldig_til` (`valid_to`) is **absent** from gjeldende packs — derive
it from **daily snapshots** plus **Lovtidend** amendment archives. Transaction
time + valid time remain the dual track the charter called for.

### 4. Lag 2 — two-tier SSB linking

**Improvement:** a two-tier linker. Topic-crosswalked retrieval raised
**Precision@5 from ~64% to ~92%** for ordinary tables; cross-cutting tables such
as **14746** (elderly care / municipal demand) still need **curated** provision
links. That preserves the charter’s “who / how many” Konsekvens goal while
matching measured retrieval quality.

### 5. Lag 3 — full FDK legal-link ingest + suggested lovhjemler

**Improvement:** ingest **all** FDK legal link classes (today only **8 of 1,610**
CPSV services carry legal links; **232** `eli:LegalResource` nodes, **~81.5%**
matching Lovdata) and **suggest lovhjemler** for unlinked services. That turns
the charter’s “prepare Lag 3” into a concrete coverage programme rather than
waiting for sparse publisher-supplied links.

### 6. Validation — fast Python gate + pyshacl at CI/publication

**Improvement:** keep the in-parser **Python validator** (`schema.yaml`) for the
tight parse loop (**754** laws in **~4.6 s**) and add **pyshacl** as the CI /
publication SHACL gate. The Phase 1B shapes catch **3 of 3** injected defects
(missing/non-canonical ELI, non-ISO `valid_from`, illegal HJEMLER/CONTAINS
endpoints). The fast Python gate remains the parse-loop backstop.

### Unchanged pending experiments

These charter components are **not** displaced by the Dec 18 measurements and
remain as in the proposal until exercised:

- **Airflow** (orchestration)
- **MinIO** (raw NLOD / pack provenance)
- **vLLM** / local LLM serving (residual extraction + RAG)
- **Qdrant** (vector index)
- API / **UI**

**Planned path (refined):**

1. Keep `schema.yaml` as the contract; publish matching **SHACL** shapes
   (pyshacl in CI) for ELI and `gyldig_fra` / `gyldig_til`.
2. Load Phase 1 JSON into **PostgreSQL 17** (bitemporal columns from
   `valid_from` / `valid_to` + snapshot/Lovtidend-derived end dates) and project
   to **Oxigraph** for SPARQL.
3. Orchestrate pack fetch and load with **Airflow**; store raw NLOD packs in
   **MinIO** (proposal §3.2).

## Data contracts (Phase 1)

| Artifact | Contract |
| --- | --- |
| Input | Lovdata NLOD 2.0 XML-compatible HTML (file or `*.tar.bz2` member) |
| Schema | `core/agents/law_graph_agent/law_graph_agent/schema.yaml` |
| Output | Deterministic JSON: `{ "meta", "nodes", "edges" }` |
| Validation | Structural validation against `schema.yaml` before emit |
| Agent mission | `core/agents/law_graph_agent/mission.md` (Issue [#1](https://github.com/yazzamanz/opengovernancelab/issues/1)) |

## Architecture diagram

```mermaid
flowchart TB
  subgraph charter [Proposal layers — not Digdir-issued]
    L1[Lag 1 Regelverk]
    L2[Lag 2 Konsekvens<br/>SSB e.g. 14746]
    L3[Lag 3 Tjenester<br/>CPSV-AP-NO]
    L4[Lag 4 Saksbehandling<br/>future]
    L5[Lag 5 Statsbudsjett<br/>future]
  end

  subgraph phase1 [Phase 1 stepping stone]
    LD[Lovdata NLOD]
    LGA[law_graph_agent<br/>Python → JSON]
    SCH[schema.yaml]
  end

  subgraph planned [Planned runtime — refined]
    AF[Airflow — pending]
    MO[MinIO — pending]
    PG[PostgreSQL 17 bitemporal SoT]
    OXI[Oxigraph SPARQL projection]
    SHACL[pyshacl CI gate]
    QDR[Qdrant — pending]
  end

  subgraph ogl [OGL agentic core — not a proposal layer]
    OA[Outcome Accounts]
    DR[Decision Records]
  end

  LD --> LGA --> SCH
  LGA --> L1
  SCH -.-> SHACL
  LGA -.-> PG
  PG --> OXI
  AF --> MO
  AF --> LGA
  L1 --> L2 --> L3
  L3 -.-> L4
  L3 -.-> L5
  L1 --> OA
  L2 --> OA
  OA --> DR
  LGA -.-> QDR
```

## Roadmap

### Phase 1 — Lag 1 Regelverk

- Architecture aligned to the five layers in the Digdir charter **proposal**, with the Dec 18 stack refinements above.
- Foundational `law_graph_agent`: mission, schema (ELI + temporal fields), deterministic Lovdata parser, fixtures, CLI, tests.
- JSON output as stepping stone toward PostgreSQL 17 + Oxigraph + pyshacl.

### Phase 1B — sentrale forskrifter, SHACL, store benchmark

- Ingest `gjeldende-sentrale-forskrifter` (SHA-256 pin), emit `forskrift:{lov_id}` nodes with dokid + canonical ELI, and `HJEMLER` from `dd.basedOn`.
- Deterministic regulations export (`regulations.jsonl` / `based_on.jsonl` / NLOD 2.0 manifest) for Lag-3 consumers (issue #23); derived outputs stay out of git.
- pyshacl CI gate with injected-defect tests (real-XML fixture + pack SHACL).
- Reproducible PostgreSQL 17 / Oxigraph / AGE benchmark and the decision note above.

### Phase 2 — Lag 2 Konsekvens

- Two-tier SSB linking (topic-crosswalked retrieval + curated links), starting with **14746** (elderly-care / municipal demand under Lag 2).

### Phase 3 — Prepare Lag 3 Tjenester

- Ingest all FDK legal link classes; suggest lovhjemler for unlinked CPSV services; flag services when law changes.

## Repository map

| Path | Purpose |
| --- | --- |
| `docs/architecture.md` | This specification |
| `docs/contract/CONTRACT.md` | Shared data contract (v0.1, proposed): ids, provenance, licences across tracks |
| `docs/adr/0001-national-core-vs-tenant-configuration.md` | Proposed hypothesis: national core vs per-tenant kommune configuration |
| `core/agents/law_graph_agent/` | Foundational Lag 1 structure agent (schema 1.3.0; forskrift ids `forskrift:{lov_id}`) |
| `Lovgraf_Norge_Digdir_Strategi.pdf` | Proposal to Digdir (not Digdir-issued/endorsed): five layers, pilot, Vedlegg A; stack refined in Decision note above |
| `Lovgraf_Norge_Digdir_Strategi.NOTE.md` | Ownership note: proposal to Digdir, basis for pilot decision |
| `Examples/` | Worked examples. `first-law/` takes an Act from another country to the database |
| `docs/adopt/` | The guide for starting the project in another country |
