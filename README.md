# opengovernancelab

Open Governance Lab — an open-source, AI-driven, human-in-the-loop policy stack. It connects official data (stats & laws), runs transparent simulations, checks legal/equity constraints, and provides an open UI for proposals, evidence, and critique — closing the loop via Outcome Accounts and Decision Records. Deployable anywhere: inject laws and regulations, hook up your stats, and go governance.

**See it running:** [forvaltningstvilling.no](https://forvaltningstvilling.no), the portal "Forvaltningstvilling Norge" (in Norwegian). It is a private initiative, not a public body's service, started and owned by [Jan Eivind Raa Danielsen](https://www.linkedin.com/in/danielsenconsulting).

**Want to help?** You are welcome, by hand or with your own coding agent.

| You want to | Go to |
| --- | --- |
| Say what is wrong or missing | The form ["Si fra"](https://forvaltningstvilling.no/#feedback) on the portal (no account needed), or a [new issue](https://github.com/yazzamanz/opengovernancelab/issues/new/choose) |
| Check drafts in a field you know, such as law or kommune services | [CONTRIBUTING.md, section 2](CONTRIBUTING.md#2-review-the-drafts-if-you-know-the-field) |
| Take a task | Issues marked [`agent-ready`](https://github.com/yazzamanz/opengovernancelab/issues?q=is%3Aissue+is%3Aopen+label%3Aagent-ready), and how to do one: [CONTRIBUTING.md](CONTRIBUTING.md) |
| Point your coding agent at a task | [AGENTS.md](AGENTS.md) |
| Start the same in your own country | [docs/adopt](docs/adopt/README.md): what to take over, what to replace, and how the agents work |

Code, issues and pull requests are in English. Text on the portal is in Norwegian (bokmål); if you do not write Norwegian, say so in the pull request and we help with the wording.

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
- How we treat each other: [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md)
- What the portal keeps about its readers: the [privacy statement](https://forvaltningstvilling.no/#personvern), in Norwegian
- Charter reference: [`Lovgraf_Norge_Digdir_Strategi.pdf`](Lovgraf_Norge_Digdir_Strategi.pdf) — a **proposal to Digitaliseringsdirektoratet (Digdir)**, prepared as a basis for a pilot decision; **not** issued or endorsed by Digdir. See [`Lovgraf_Norge_Digdir_Strategi.NOTE.md`](Lovgraf_Norge_Digdir_Strategi.NOTE.md).

## Quick start

You need Python 3.11 or newer. No key, token or account is needed.

```bash
git clone https://github.com/yazzamanz/opengovernancelab && cd opengovernancelab
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest -q          # a few minutes; tests that need Lovdata's packs or the network skip themselves
.venv/bin/python scripts/docs_lint.py
```

Read one law into the graph:

```bash
.venv/bin/python -m law_graph_agent core/agents/law_graph_agent/fixtures/nlod_hol_excerpt.xml --validate-only
```

Build the whole portal on your own machine. It fetches the open sources itself, takes about ten minutes and uses about 1.5 GB of disk:

```bash
source .venv/bin/activate              # the build installs into this environment
bash scripts/netlify_build.sh          # writes the finished site to dist/
python -m http.server --directory dist # then open http://localhost:8000
```
