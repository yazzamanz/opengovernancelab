# Agent spec — law_graph_agent

| Field | Value |
| --- | --- |
| ID | `law_graph_agent` |
| Issue | [#1](https://github.com/yazzamanz/opengovernancelab/issues/1) |
| Phase | 1 |
| Input | Lovdata NLOD 2.0 XML-compatible HTML or `.tar.bz2` member |
| Output | Validated law-graph JSON (`law_graph_agent/schema.yaml`) |
| Side effects | None (pure transform) |
| Network | Not required for fixture/tests; optional later for pack download |
| Non-goals | Policy interpretation, optimization, scoring, recommendations |

Entrypoints:

- Python: `law_graph_agent.parse_path` / `parse_law_html`
- CLI: `python -m law_graph_agent` or `law-graph-agent`
