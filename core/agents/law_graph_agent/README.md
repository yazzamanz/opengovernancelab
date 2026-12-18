# law_graph_agent

Foundational Open Governance Lab agent (issue #1).

Reads Lovdata NLOD 2.0 XML-compatible HTML and emits a validated structural law graph. See `mission.md` and `schema.yaml`.

## Quick start

From the repository root (after `pip install -e ".[dev]"`):

```bash
python -m law_graph_agent fixtures/hol_excerpt.html -o /tmp/hol_graph.json
python -m pytest core/agents/law_graph_agent/tests -q
```

The CLI also accepts a local `.tar.bz2` Lovdata pack and an optional `--member` path inside the archive.

## Layout

| Path | Role |
| --- | --- |
| `mission.md` | Mission and hard guardrails |
| `schema.yaml` | Graph node/edge contract |
| `law_graph_agent/` | Python package (parser, validator, CLI) |
| `fixtures/hol_excerpt.html` | Offline *Helse- og omsorgstjenesteloven* excerpt |
| `tests/` | Deterministic unit tests |
