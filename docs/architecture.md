# Open Governance Lab — Architecture

Open Governance Lab (OGL) is an open-source, agentic, human-in-the-loop policy stack for Norwegian public governance. Humans set intent, constraints, and values. Agents ingest official sources, build a shared **law–service knowledge graph**, run transparent simulations, and emit auditable **Outcome Accounts** and **Decision Records**.

This document specifies the five-layer Norwegian stack, shared data contracts, the Phase 1–3 roadmap, and hard legal boundaries for the foundational law graph.

## Five-layer stack

| Layer | Role | Primary sources |
| --- | --- | --- |
| 1. Legal Structure Graph | Machine-readable structure, conditions, and references for statutes and regulations — no policy interpretation | Lovdata NLOD 2.0 packs (`gjeldende-lover`, `gjeldende-sentrale-forskrifter`); Digdir strategy PDF (`Lovgraf_Norge_Digdir_Strategi.pdf`) |
| 2. Public Services Catalog | Catalog of `lovpålagt tjeneste` / CPSV-AP-NO public services and life/business events | Digdir Felles datakatalog SPARQL (`https://sparql.fellesdatakatalog.digdir.no`; `data.norge.no/sparql` is only the GUI) + Resource Service REST |
| 3. Demographic Forecasting & Demand Simulator | Municipal population and household demand planes | SSB PxWebApi v2 (table **14746** and related tables) |
| 4. Funding Overlay | Budget and municipal outturn linked to legal/service nodes | DFØ statsregnskap / bevilgningshistorikk, KOSTRA via SSB, DFØ Kudos |
| 5. Elderly-care Mitigation Parameterization | Scenario levers (e.g. velferdsteknologi / digitalt tilsyn) constrained by published FoU and safety guidance | Oslo Economics / KS FoU, Helsedirektoratet, Helsetilsynet |

The **agentic core** consumes layers 1–5 to produce Outcome Accounts and Decision Records. Integration is a permanent capability: each layer is owned by one or more agents.

## Shared law–service knowledge graph

The shared graph is the join fabric between statutes and public services.

- **Legal nodes:** law, chapter, section (`paragraf`), paragraph (`ledd` / `avsnitt`), condition, reference target.
- **Service nodes (Phase 2):** `cpsv:PublicService`, `cpsvno:Service`, life/business events.
- **Digdir Vedlegg A relation edges:** `HJEMLER`, `HENVISER_TIL`, `TOLKER`, `FORARBEIDER_TIL`, `IMPLEMENTERER`, `ENDRER`, `OPPHEVER`.
- **Phase 1 scope:** extract structure, conditions, and intra/inter-statutory references from Lovdata HTML into validated graph JSON. Do **not** interpret policy or optimize outcomes.

### Legal boundary

- **Åndsverkloven § 14** — statutes, regulations, decisions, and other public documents produced by public authorities are excluded from copyright protection (the text of the law itself is reusable under that exclusion).
- **Åndsverkloven § 24** (sui generis database right) and **HR-2019-1725-A** — Lovdata’s curated database arrangement remains protected; build the graph from lawful NLOD distributions and own structuring work, not by cloning Lovdata’s proprietary database layer.

## Data contracts (Phase 1)

| Artifact | Contract |
| --- | --- |
| Input | Lovdata NLOD 2.0 XML-compatible HTML (single file or `*.tar.bz2` pack member) |
| Schema | `core/agents/law_graph_agent/law_graph_agent/schema.yaml` |
| Output | Deterministic JSON graph: `{ "nodes": [...], "edges": [...], "meta": {...} }` |
| Validation | Structural validation against `schema.yaml` before emit |
| Agent mission | `core/agents/law_graph_agent/mission.md` (Issue [#1](https://github.com/yazzamanz/opengovernancelab/issues/1)) |

Phase 2 adds CPSV-AP-NO service nodes and `HJEMLER` joins. Phase 3 adds municipal demand/mitigation simulation payloads that reference graph node IDs in Outcome Accounts and Decision Records.

## Architecture diagram

```mermaid
flowchart TB
  subgraph sources [Official sources]
    LD[Lovdata NLOD HTML / tar.bz2]
    DIG[Digdir Felles datakatalog<br/>SPARQL + Resource REST]
    SSB[SSB PxWebApi v2<br/>14746+]
    DFO[DFØ statsregnskap / Kudos<br/>+ KOSTRA]
    VFT[Velferdsteknologi FoU<br/>+ Helsetilsynet]
  end

  subgraph graph [Shared law–service knowledge graph]
    LGA[law_graph_agent<br/>Phase 1]
    SVC[CPSV connector<br/>Phase 2]
    KG[(Structure · Conditions · References<br/>Vedlegg A edges)]
  end

  subgraph sim [Simulation plane]
    DEM[Demand simulator<br/>Phase 3]
    MIT[Elderly-care mitigation<br/>Phase 3]
    BUD[Funding overlay<br/>Phase 3]
  end

  subgraph core [Agentic core]
    OA[Outcome Accounts]
    DR[Decision Records]
  end

  LD --> LGA --> KG
  DIG --> SVC --> KG
  SSB --> DEM
  DFO --> BUD
  VFT --> MIT
  KG --> DEM
  KG --> MIT
  KG --> BUD
  DEM --> OA
  MIT --> OA
  BUD --> OA
  OA --> DR
```

## Roadmap

### Phase 1 — this PR

- Architecture specification (this document).
- Foundational `law_graph_agent` resolving issue #1: mission, schema, Lovdata HTML parser, offline fixture, CLI, tests.

### Phase 2 — next PR

- Digdir CPSV-AP-NO SPARQL / Resource Service connector.
- Join public services to statutory nodes via `HJEMLER` and related Vedlegg A edges.

### Phase 3 — following PR

- SSB table 14746 (+ related) municipal demand simulator.
- DFØ / KOSTRA funding overlay and elderly-care mitigation parameterization.
- Emit Outcome Accounts and Decision Records from the agentic core.

## Repository map

| Path | Purpose |
| --- | --- |
| `docs/architecture.md` | This specification |
| `core/agents/law_graph_agent/` | Foundational law-structure agent |
| `Lovgraf_Norge_Digdir_Strategi.pdf` | Digdir strategy + Vedlegg A relation model |
| `Examples/` | Reserved for end-to-end examples (later phases) |
