# opengovernancelab

Open Governance Lab — an open-source, AI-driven, human-in-the-loop policy stack. It connects official data (stats & laws), runs transparent simulations, checks legal/equity constraints, and provides an open UI for proposals, evidence, and critique — closing the loop via Outcome Accounts and Decision Records. Deployable anywhere: inject laws and regulations, hook up your stats, and go governance.

## The Agentic Core

OpenGovernanceLab is built around an agentic core.

Every capability in the system — ingesting laws, building ontologies, running simulations, proposing improvements, evolving UI, and managing infrastructure — is implemented as an agent or a composition of agents.

This makes integration a permanent capability, not a one-time project.

Humans provide intent, constraints, and values. Agents execute, integrate, simulate, and explain.

## Start here

- Architecture (5-layer Norwegian stack + roadmap): [`docs/architecture.md`](docs/architecture.md)
- Foundational agent (issue #1): [`core/agents/law_graph_agent/`](core/agents/law_graph_agent/)
- Project knowledge base (consolidated notes from the OpenGovernance.ai project: legal framework, architecture, pilot plan, open questions): [`docs/notes/project-knowledge-base.md`](docs/notes/project-knowledge-base.md)
- Charter reference: [`Lovgraf_Norge_Digdir_Strategi.pdf`](Lovgraf_Norge_Digdir_Strategi.pdf) — a **proposal to Digitaliseringsdirektoratet (Digdir)**, prepared as a basis for a pilot decision; **not** issued or endorsed by Digdir. See [`Lovgraf_Norge_Digdir_Strategi.NOTE.md`](Lovgraf_Norge_Digdir_Strategi.NOTE.md).

## Phase 1 quick start

```bash
pip install -e ".[dev]"
python -m law_graph_agent core/agents/law_graph_agent/fixtures/nlod_hol_excerpt.xml --validate-only
pytest -q
```
