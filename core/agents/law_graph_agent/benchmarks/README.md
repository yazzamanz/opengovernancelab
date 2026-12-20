# Law-graph store benchmark (Phase 1B)

Reproducible comparison of three query engines on the **same** structure-only
graph:

| Engine | Role | Query language |
| --- | --- | --- |
| **PostgreSQL 17** (plain tables + recursive CTE) | Source-of-truth baseline | SQL |
| **Oxigraph** | RDF/SPARQL read projection | SPARQL 1.1 |
| **Apache AGE** | Charter openCypher path | openCypher |

Queries (see `queries.json`):

1. **(a)** Which forskrifter rest on § X of a given law (`HJEMLER`, walking `CONTAINS` up to the forskrift).
2. **(b)** Transitive `ENDRER` amendment chains.
3. **(c)** Sections cited by at least N documents (`HENVISER_TIL` fan-in).

Gold answers for the fixture live in `queries.json`. Parity is checked against
those gold sets (SQL is the operational reference when it runs).

This suite is **structure-only**: it measures load and query behaviour, not
legal interpretation.

## Quick start

From the repository root:

```bash
# Dev extras cover pyshacl/rdflib (SHACL gate). Benchmark extras are pinned:
pip install -e ".[dev,bench]"   # pyoxigraph==0.5.14, psycopg[binary]==3.3.10

# Full orchestration (skips engines that are not available)
python core/agents/law_graph_agent/benchmarks/run_all.py
```

Pinned images: **`postgres:17`**, **`apache/age:release_PG17_1.7.0`** (AGE 1.7 on PG17).
Do not use the bare `apache/age` name: it resolves to `latest`, which on 18 Dec 2026 was AGE 1.8.0 on PostgreSQL 18 and failed the corpus run.
`run_all.py` writes results JSON with engine versions, UTC timestamp,
warmup/repeat counts, median latency, and raw per-query timings.

Results are written to
`core/agents/law_graph_agent/benchmarks/results/benchmark_results.json`
with `load_time_ms`, per-query `query_latency_ms` / `raw_timings_ms`, and parity flags.

Override the graph: `BENCH_GRAPH=/path/to/graph.json` or `--graph`.

Corpus run (combined laws + forskrifter; SQL is the parity baseline):

```bash
python core/agents/law_graph_agent/benchmarks/build_corpus_graph.py \
  --out /tmp/nlod/corpus_graph.json
BENCH_PG_DSN='dbname=ogl_bench port=5433' \
BENCH_QUERIES=core/agents/law_graph_agent/benchmarks/queries_corpus.json \
python core/agents/law_graph_agent/benchmarks/run_all.py \
  --graph /tmp/nlod/corpus_graph.json \
  --out core/agents/law_graph_agent/benchmarks/results/corpus_benchmark_results.json
```

## PostgreSQL 17

Preferred: Docker.

```bash
docker run --name ogl-pg -e POSTGRES_PASSWORD=ogl -p 5432:5432 -d postgres:17
export DATABASE_URL=postgresql://postgres:ogl@localhost:5432/postgres
python core/agents/law_graph_agent/benchmarks/run_pg.py --engine postgres
```

Local server: create a database and set `DATABASE_URL` or `BENCH_PG_DSN`
(default `dbname=ogl_bench`). Schema is `load_postgres.sql` (plain `nodes` /
`edges` tables). Queries use `WITH RECURSIVE`.

If Postgres or `psycopg` is missing, `run_pg.py --engine auto` falls back to
**in-process SQLite** with the same recursive CTEs so parity can still be
checked. That smoke mode is not a stand-in for production latency numbers.

## Oxigraph

In-process (preferred):

```bash
pip install pyoxigraph
python core/agents/law_graph_agent/benchmarks/run_oxigraph.py
```

HTTP server:

```bash
# example: oxigraph_server --location /tmp/oxigraph --bind 127.0.0.1:7878
export OXIGRAPH_URL=http://127.0.0.1:7878
python core/agents/law_graph_agent/benchmarks/run_oxigraph.py
```

RDF is produced by `law_graph_agent.rdf_export.graph_dict_to_rdf`.

## Apache AGE

Docker:

```bash
docker run --name ogl-age -e POSTGRES_PASSWORD=ogl -p 5433:5432 -d apache/age:release_PG17_1.7.0
export DATABASE_URL=postgresql://postgres:ogl@localhost:5433/postgres
python core/agents/law_graph_agent/benchmarks/run_age.py
```

The image must provide `CREATE EXTENSION age`. Local packages such as
`postgresql-16-age` also work if `LOAD 'age'` succeeds.

## Individual runners

```bash
python core/agents/law_graph_agent/benchmarks/run_pg.py
python core/agents/law_graph_agent/benchmarks/run_oxigraph.py
python core/agents/law_graph_agent/benchmarks/run_age.py
```

Exit code `0` means the engine ran and matched gold; `1` means a parity miss;
`2` means the engine was skipped.

## What the combined graph leaves out

`build_corpus_graph.py` prints, and writes to `meta`, what became of every file in the two packs (issues #58 and #59):

- `files` per pack and `documents`: 754 law files and 5,276 regulation files give 6,025 documents.
- `files_left_out`: files the parser could not read, with its reason. In the pinned packs there are none: the four old laws without sections (`nl-17410217-000`, `nl-18120225-000`, `nl-18450607-000`, `nl-19831223-076`) are bare law nodes since issue #113 and are counted in `documents_without_sections`. Any other error stops the build.
- `documents_without_sections`: a document with no sections is kept as a document with no children (1,298: 1,294 regulations that are a heading only, and four old laws written as running text).
- `same_document_id`: the Constitution is in the pack in bokmål and in nynorsk under one id. The bokmål file is kept and the nynorsk file left out whole. Before this, the graph had the nynorsk titles and structure with eight nodes from the bokmål file added.

The graph is now 620,837 nodes and 668,180 edges.

## Corpus results

`results/corpus_benchmark_results.json` is the run of 19 Dec 2026 on the pinned
images, on the graph as it was built then (620,839 nodes and 668,193 edges; two nodes and 13 edges more than now, see above), one warm-up and seven timed runs per
query. All three engines completed and agreed with the SQL baseline. The corpus
query set has no gold answers, so `parity_vs_gold` in that file is true without
having checked anything; `parity_vs_sql` is the check that counts.

The AGE part took over eight hours: "forskrifter on one law" ran for about an
hour each time. Start it in the background. `docs/architecture.md` §2 has the
table and what the figures do not show. When the run is repeated, commit the
new results file and update that section in the same change.
