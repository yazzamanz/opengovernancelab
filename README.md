# opengovernancelab

Open Governance Lab — an open-source, AI-driven, human-in-the-loop policy stack. It connects official data (stats & laws), runs transparent simulations, checks legal/equity constraints, and provides an open UI for proposals, evidence, and critique — closing the loop via Outcome Accounts and Decision Records. Deployable anywhere: inject laws and regulations, hook up your stats, and go governance.

## Why: Democracy 2.0

Democracy must keep pace to harness AI for the people's benefit. This repository is the open governance part of that idea: a continuous loop where laws, regulations and services are improved (propose, simulate, involve, decide, implement, measure), and where the next round starts with evidence, not opinion. Every step reads from and writes back to one open governance twin: the law graph, its consequences in Statistics Norway's figures, and the services tied to their legal basis. The owner's intent, and where the build stands in it, is in [`docs/design/2026-12-21-democracy-2-0-the-development-loop.md`](docs/design/2026-12-21-democracy-2-0-the-development-loop.md).

## The Agentic Core

OpenGovernanceLab is built around an agentic core.

Every capability in the system — ingesting laws, building ontologies, running simulations, proposing improvements, evolving UI, and managing infrastructure — is implemented as an agent or a composition of agents.

This makes integration a permanent capability, not a one-time project.

Humans provide intent, constraints, and values. Agents execute, integrate, simulate, and explain.

Agents also do what people have little time for: they read across sources and fields, point out what is changing, and propose alternatives. Every fact links to its source, AI's analysis and proposals are marked as such, and people validate and decide. The principle is in [`AGENTS.md`](AGENTS.md#what-we-build-ai-analysis-with-people-in-control).

## Start here

- Architecture (5-layer Norwegian stack + roadmap): [`docs/architecture.md`](docs/architecture.md)
- Foundational agent (issue #1): [`core/agents/law_graph_agent/`](core/agents/law_graph_agent/)
- Project knowledge base (consolidated notes from the OpenGovernance.ai project: legal framework, architecture, pilot plan, open questions): [`docs/notes/project-knowledge-base.md`](docs/notes/project-knowledge-base.md)
- Report a vulnerability or a harmful error: [`SECURITY.md`](SECURITY.md)
- Charter reference: [`Lovgraf_Norge_Digdir_Strategi.pdf`](Lovgraf_Norge_Digdir_Strategi.pdf) — a **proposal to Digitaliseringsdirektoratet (Digdir)**, prepared as a basis for a pilot decision; **not** issued or endorsed by Digdir. See [`Lovgraf_Norge_Digdir_Strategi.NOTE.md`](Lovgraf_Norge_Digdir_Strategi.NOTE.md).

## Phase 1 quick start

```bash
pip install -e ".[dev]"
python -m law_graph_agent core/agents/law_graph_agent/fixtures/nlod_hol_excerpt.xml --validate-only
pytest -q
```
