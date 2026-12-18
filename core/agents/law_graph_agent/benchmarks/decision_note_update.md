# Decision note update — graph store benchmark (paste into docs/architecture.md)

Replace the preliminary “result JSON exists; benchmark scripts are not yet in
this repo” sentence in **§2 Graph store** with a paragraph of this form once
`benchmarks/results/benchmark_results.json` has been produced on the target
corpus:

> A reproducible Phase 1B suite (`core/agents/law_graph_agent/benchmarks/`)
> loads the same structure-only graph into **PostgreSQL 17** (plain tables +
> recursive CTE), **Oxigraph** (SPARQL), and **Apache AGE** (openCypher) and
> checks three query families: (a) forskrifter grounded in § X of a law via
> `HJEMLER`, (b) transitive `ENDRER` chains, and (c) `HENVISER_TIL` fan-in.
> On *[corpus / fixture name, N nodes / M edges]*, load times were
> PostgreSQL *[x]* ms, Oxigraph *[y]* ms, AGE *[z]* ms; median query latency
> on the shared set was PostgreSQL *[…]* ms, Oxigraph *[…]* ms, AGE *[…]* ms.
> Result parity against the gold answers was *[pass/fail per engine]*.
> These measurements *[support / revise]* the Phase 1 decision to keep
> PostgreSQL 17 as the bitemporal source of truth and Oxigraph as the RDF
> projection, with AGE retained only if a later corpus run closes the latency
> and multi-relation gap reported on 18 Dec.

If a given engine was skipped (no Docker, no AGE extension, no pyoxigraph),
say so in the same paragraph and do not invent timings.
