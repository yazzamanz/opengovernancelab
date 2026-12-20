# ogl_publish

From pinned inputs to a build the read API answers from. The decision and the reasons are in [ADR 0002](../../docs/adr/0002-builds-read-only-database-and-read-api.md).

```
python -m ogl_publish build --corpus-graph GRAPH.json --out builds/ --publish
python -m ogl_publish load builds/<build id> --out served/
python -m ogl_publish serve served/<build id>.sqlite        # http://127.0.0.1:8000/v1/openapi.json
```

`GRAPH.json` is the combined law graph from `core/agents/law_graph_agent/benchmarks/build_corpus_graph.py`.

| File | What it is |
| --- | --- |
| `tables.py` | What a table is. One description checks rows, creates the database table and feeds the API document |
| `build.py` | Inputs with licence flags, hard checks, the manifest `build.json`, the build id (a checksum of input bytes, what is stated about each input, tables, checks and this package's source), and `publish` |
| `steps/` | One module per layer or value case. `lawgraph.py` writes `document`, `chapter`, `section`, `reference` |
| `store.py` | Loads a build into `<build id>.sqlite`, read-only, with indexes and word search |
| `api.py` | The WSGI application. `ROUTES` is the list of everything it answers |

## Adding a value case

1. Describe its tables with `Table` and fill them in a step in `steps/`. Name the inputs the rows come from in `sources`, and add hard checks with `build.check`.
2. Add the step to `STEPS` in `__main__.py`.
3. Add routes to `ROUTES` in `api.py`. A handler returns an `Answer` and names the tables it read; the envelope does the rest.
4. Add tests in `tests/test_publish*.py`. `test_every_route_answers_with_the_envelope` covers a new route by itself.

## What it does not do yet

- It reads the law graph only. Services, forms, user groups, budget, Storting and consultations have no step.
- No schedule, no hosting, no keys or rate limits (issue #125).
- Word search has no stemming and its quality is not measured.
