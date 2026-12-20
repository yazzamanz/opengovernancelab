---
title: "ADR 0002: immutable builds, one read-only database file per build, and a stateless read API"
type: adr
date: 2026-12-20
status: proposed
source: "the owner's instruction in chat on 20 Dec 2026 to start building the value cases on an architecture that scales; written by the builder session (AI)"
related:
  issues: [37, 96, 116, 117, 118, 119, 120, 121, 122, 123, 124, 125]
  prs: []
depends_on: "the design note of 19 Dec 2026 for the running stack; this record decides its Parts 1 to 3 and the word-search half of Part 4"
sources:
  - id: stack-design
    title: "The full running stack: open portal, API, search and simulations (design, proposed)"
    url: https://github.com/yazzamanz/opengovernancelab/blob/main/docs/design/2026-12-19-open-portal-api-forecast-simulation.md
    kind: owner
  - id: value-cases
    title: "Value cases on current foundation (research report, 20 Dec 2026)"
    url: https://github.com/yazzamanz/opengovernancelab/issues/125
    kind: owner
    note: "the report is not committed; issues 116 to 125 carry its twelve cases"
  - id: sqlite-fts5
    title: "SQLite FTS5 extension"
    url: https://www.sqlite.org/fts5.html
    kind: independent
  - id: measured
    title: "Our own run on the pinned packs, 20 Dec 2026"
    url: https://github.com/yazzamanz/opengovernancelab/tree/main/core/publish
    kind: owner
    note: "figures in the section Measured"
---

# ADR 0002: immutable builds, one read-only database file per build, and a stateless read API

Status: **proposed**. Only the owner marks it accepted. The code this record describes is in `core/publish/` and runs.

## Context

Twelve value cases are open as issues 116 to 125 [value-cases]. Each is a question asked of data the project already computes. Until now the answer to each was a file a person made by running a program, and the site read one prebuilt file for six sections. That does not scale in three ways:

- **Cases.** Each new case would be a new script, a new file format and a new page that reads it.
- **Data.** The law graph alone is 622,000 nodes. A browser cannot read it as one file.
- **Readers.** Nothing can be asked by another program.

The design note for the running stack [stack-design] already sets the principles: a figure never travels without its source, only what passed is published, every answer names its build. This record decides how the first three parts of that note are built, and where it departs from the note.

## Decision

**1. A build is a folder of tables, checked and never changed.** A step reads pinned inputs and writes rows into tables. A table is described once (columns, key, indexes, which columns word search reads, which inputs it comes from), and that one description checks the rows, creates the database table and feeds the API document. The build's id is a checksum over the bytes of the inputs, what the build states about each input (licence, whether it is verified, dates, attribution), the tables, the checks and the package's own source. The same inputs, terms and code give the same id and the same bytes; a changed licence flag or a changed check gives another build. Hard checks run in the build; if one fails the build is written, for reading why, and is not published.

**2. One build is loaded into one database file that is only read.** The file is SQLite, named by the build id, made once and then set read-only. Serving a new build is putting a new file beside the old one and moving a pointer; going back is moving it back.

**3. The read API is a stateless program over that file.** It only answers `GET`. Every answer has the envelope of the design note: data, build, provenance with licence and whether the licence is verified, class of statement, caveats. Lists are paged by key, so the thousandth page costs the same as the first. An answer depends only on the request and the build, and carries an `ETag`, so a cache in front can keep it.

**4. A value case is tables, routes and a page, and nothing else.** A case adds a step that fills its tables and entries in the route list. The build, the loader, the envelope, paging, errors and the API document are shared and are not touched.

**5. Word search is in the same file** (FTS5 [sqlite-fts5]), over section text and document titles. A hit is a record with words from the source. No text is generated.

## Why this scales

- **More readers:** the API holds no state and the file is never written, so it runs in as many processes on as many machines as needed, each with a copy of the same file, behind an ordinary cache. Inside a process each thread has its own read-only connection; a test runs eight threads against one application and compares every answer with the single-thread answer (the first version shared one connection and gave wrong answers under threads; QA found it). There is no database server to size, fail over or keep in step.
- **More data:** tables are loaded in batches and never held whole by the API; every list is paged by key on an index.
- **More cases and layers:** a new table costs a description and a step. The envelope takes its provenance from the build's manifest, so a new source's licence appears on answers without code in the route.
- **More builds:** a build is a folder and a file. Old builds stay readable, so an answer can be reproduced from its build id.

## Where this departs from the design note

The note says PostgreSQL, one schema per build, because search and stored simulation runs need a database server [stack-design]. This record uses a read-only SQLite file per build for everything that is only read, for three reasons: no server has to run for the read side; a build and its database are the same unchangeable thing; and tests and a person at a desk run exactly what production runs.

It does not rule PostgreSQL out. Two things in the note need writes: review decisions (Part 9) and stored simulation runs (Part 6). They are not built yet and will need a database server when they are. The tables are described once and the queries are plain SQL, so a loader into PostgreSQL replaces one module (`store.py`). Search by meaning (vectors) is also not decided here; the note says it is switched on only if a measurement supports it.

The RDF projection and the store benchmark stay with issue #37.

## Measured

On the combined graph of the two pinned packs (pull request 126's head), on one desk machine [measured]:

| | |
| --- | --- |
| Tables | document 6,029; chapter 21,896; section 99,680; reference 158,472 |
| Build, from the graph file | under a minute |
| Loading the database file | 3 seconds; 260 MB |
| What refers to forvaltningsloven § 28 | 222 references (179 `HENVISER_TIL`, 43 `HJEMLER`), about 1 ms |
| What refers to forvaltningsloven or any of its sections | 2,274 references, about 3 ms for a page |
| Word search over 99,680 sections | under 1 ms |

These are single requests on one machine. No load test has been run.

## Consequences

- The six-section site file and `site/build_data.py` stay as they are until the pages for the cases replace them.
- Every later layer (services, forms, user groups, budget, Storting, consultations) enters as a step with its own inputs and licence flags. Until a layer has a step, the API does not have it.
- Word search has no stemming: "barnehage" does not find "barnehager" unless the reader writes `barnehage*`. Whether that is good enough is to be measured against a hand-made test set that QA holds, as the design note says.
- Unreviewed content enters a build shown and marked. The owner made decision 1 of the design note on 20 December 2026: it is shown, and the mark on the page is "Ikke validert". The first such table is `duty_candidate`.

## Not decided here

Hosting, the schedule that pulls the packs, keys and rate limits, the portal's pages, and who operates the service. Issue #125 carries the first three.
