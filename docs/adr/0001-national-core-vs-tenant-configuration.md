# ADR: National core vs tenant configuration model for kommune deployment

| | |
| --- | --- |
| **Status** | Proposed |
| **Date** | 2026-12-18 |
| **Related** | PR #22 |
| **Discussion** | Design discussion with the repository owner, Jan Eivind Danielsen, on 18 December 2026 |
| **Working name** | open, loosely chained, non-black box |

**Status** is Proposed for the deployment model in Context through Validation
plan: a hypothesis to validate, not a settled decision.
[Principle: Openness as counterweight and risk](#principle-openness-as-counterweight-and-risk)
is separate: a guiding principle set by the owner, not part of that hypothesis.
[Why this matters (Jan Eivind Danielsen's framing)](#why-this-matters-jan-eivind-danielsens-framing)
is his framing, not a settled project claim.
[Future scope: runtime environments for service production](#future-scope-runtime-environments-for-service-production)
is a noted future direction attributed to Jan, not a committed roadmap item.
[Concept: The system as a digital twin of governance](#concept-the-system-as-a-digital-twin-of-governance)
is Jan's concept and preference, not a settled architecture decision.

The sections from Context through Validation plan capture that discussion as a
**hypothesis**. They do not adopt a deployment architecture, and they do not
change the
five-layer charter in
[`Lovgraf_Norge_Digdir_Strategi.pdf`](../../Lovgraf_Norge_Digdir_Strategi.pdf).
That PDF is the owner's proposal to Digitaliseringsdirektoratet (Digdir),
prepared as a basis for a pilot decision. It is not issued or endorsed by
Digdir. See
[`Lovgraf_Norge_Digdir_Strategi.NOTE.md`](../../Lovgraf_Norge_Digdir_Strategi.NOTE.md).

Jan's working name for this architecture principle is **open, loosely chained, non-black box**.

## Context

Open Governance Lab is built to be deployed for kommuner, but most of what looks
like local kommune content is state-determined. Laws mandate what must be
delivered. Regulations (*forskrifter*) define how. Digdir's service catalog is
the national template. What the kommune actually owns is a discretionary layer:
prioritization, local supplements, and staffing.

That split suggests three planes, not a database per kommune:

1. **National core.** A shared core, versioned once for the whole country:
   the law graph (Lag 1 – Regelverk), the forskrift graph, and the reference
   extractor that keeps those graphs linked. Every tenant reads this core. No
   kommune forks it.
2. **Per-tenant configuration.** A thin configuration layer on top of the
   national core — **not** a separate database per kommune. KOSTRA figures,
   local service catalogs, and budget scenarios are configuration that points
   at national-core identifiers.
3. **Simulation.** A plane for composing regulatory changes and seeing their
   effects, without writing those compositions back into the national core or
   into another tenant's configuration.

KOSTRA is the feedback loop. Reported local outcomes flow back to show how the
national rules play out per kommune. The numbers are local; the rules they
illustrate are national. The figures therefore belong in tenant configuration,
not in the law graph.

### How this sits on the charter

The charter layers in `Lovgraf_Norge_Digdir_Strategi.pdf` stay as proposed.
This ADR does not add, remove, rename, or renumber them. It only proposes how
local deployment sits on top of that stack:

| Charter layer | Role in this hypothesis |
| --- | --- |
| **Lag 1 – Regelverk** | The national core: law graph, forskrift graph, and reference extractor, versioned once for the country. |
| **Lag 2 – Konsekvens** | KOSTRA and other reported local outcomes as the per-kommune feedback loop on national rules. Tenant configuration, not a second legal graph. |
| **Lag 3 – Tjenester** | Digdir's service catalog as the national template. A kommune catalog is configuration: which template services it runs, plus local supplements. |
| **Lag 4 – Saksbehandling** *(future)* | Unchanged. Case handling is not pulled into this deployment hypothesis. |
| **Lag 5 – Statsbudsjett** *(future)* | Budget scenarios are named as tenant configuration so a later fiscal join has a place to sit. The layer itself stays future work. |

The simulation plane is not a sixth charter layer. It composes candidate
changes against the national core and reads effects through the layers above.
The agentic core in this repository (Outcome Accounts, Decision Records) is
also unchanged by this note; it remains an addition on top of the proposal, not
one of Lag 1–5.

## Decision

**Proposed, not accepted:** treat kommune deployment as configuration on one
national core, plus a separate simulation plane.

- Version the national core once for the country (law graph, forskrift graph,
  reference extractor).
- Represent each kommune as a tenant configuration record — KOSTRA figures,
  local service catalog, budget scenarios — that references national-core IDs.
- Do not provision a separate database per kommune for law, regulation, or the
  national service template.
- Run regulatory what-ifs in the simulation plane. Simulations observe effects;
  they do not become the core and they do not become another tenant's
  configuration.

Promote this from Proposed only if the validation plan below confirms the
split on real data.

## Consequences

If the hypothesis holds:

- Operators publish one national core. Kommuner differ by configuration, not
  by a forked legal graph.
- Discretionary local choices (prioritization, local supplements, staffing)
  stay in the tenant layer, where they can change without a new national
  version.
- KOSTRA remains comparable across kommuner because every tenant reports
  against the same versioned rules.
- A regulatory change is either a new national-core version or a simulation.
  It is not a quiet edit inside one kommune's copy of the law.
- The charter proposal is untouched. Local deployment is a seating of Lag 1–5,
  not a revision of them.

If the hypothesis is weak, the costly reading is the one to avoid: standing
up per-kommune databases of "local law" that mostly duplicate state-determined
rules, then being unable to say which version of the country a tenant is on.

## Risks

**Main risk:** tenant data leaking back into the national core as if it were
law. A kommune's KOSTRA figure, local supplement, staffing choice, or simulated
amendment would then be read as a national rule.

Mitigations to consider (none of these is chosen as an implementation yet):

- **One-way dependency.** Tenant configuration references national-core IDs.
  It never writes to the core.
- **Separate named graphs or schemas, with provenance.** Tenant triples carry
  an explicit origin mark, `origin=tenant`, and live outside the core graphs.
- **Validation.** SHACL (or the same publication gate the charter already
  calls for) rejects tenant-origin triples in core graphs.

A second risk is mis-classifying services: treating a purely local service as
a national mandate, or treating a state-mandated service as a local invention.
The first experiment in the validation plan measures that share before the
hypothesis is treated as fact.

## Validation plan

These are experiments on real data. They confirm or refute the hypothesis.
They are not a build plan.

1. **Mandate share (Altinn / FDK).** Take one sample kommune. List its
   services as published in Altinn and FDK. Classify each service as:
   - mapped to a national legal mandate (lov or forskrift) that the national
     core can identify;
   - a Digdir national-catalog service with only local parameterization;
   - purely local — no national mandate and not in the national catalog.
   Record the share. The hypothesis is supported if most services fall in the
   first two classes and the purely local remainder is discretionary
   configuration (prioritization, local supplements, staffing). It is
   weakened if a large share cannot be attached to a national mandate or the
   national catalog without inventing law.

2. **One tenant as configuration, then isolation.** Prototype a single
   kommune — that kommune's KOSTRA figures plus its local services — as
   configuration on an unchanged national core. Check isolation:
   - tenant records reference core IDs and do not write into the core;
   - loading the tenant leaves the core graph identical;
   - a second tenant does not see the first tenant's KOSTRA figures or local
     services;
   - a validation pass rejects any triple marked `origin=tenant` that has
     landed in a core graph.

3. **KOSTRA feedback spot check.** For the same kommune, trace a reported
   KOSTRA figure to the national rule it illustrates, and confirm the figure
   stays in tenant configuration rather than becoming a legal node.

4. **Simulation non-interference.** Compose one regulatory change in the
   simulation plane, read an effect against that tenant's KOSTRA figures or
   services, and confirm the national-core version is unchanged.

If experiment 1 shows a large purely local remainder that cannot be expressed
as discretionary configuration, this hypothesis should stay Proposed or be
rejected. If experiment 2 cannot keep tenant triples out of the core, the
tenancy shape is wrong even when the mandate share is high.

## Principle: Openness as counterweight and risk

**Standing:** Guiding principle set by the repository owner, Jan Eivind
Danielsen. Unlike the deployment hypothesis above, this section is not Proposed and not
a hypothesis to validate. It stands as direction for the work.

**Working name:** open, loosely chained, non-black box. That exact phrase is
the working name of this architecture principle.

The openness of the system (open source, available to any politician,
journalist or citizen to challenge, explore and improve) is both its greatest
strength and a risk. Openness means the projection of law can be audited,
forked and corrected, so no single institution becomes a black box. But it
also means anyone can point at the graph and say "the computer says", treating
a projection as a verdict. The discipline that prevents this is
non-negotiable: gold-standard evaluation numbers, QA gates, and the
human-in-the-loop design. These are not overhead; they are what keeps the
graph a map rather than an authority on what the law means. This principle
should guide all future architecture and product decisions.

## Why this matters (Jan Eivind Danielsen's framing)

**Standing:** Jan Eivind Danielsen's framing. This is his belief, paraphrased.
It is not a settled project claim, not part of the Proposed deployment
hypothesis, and not itself the guiding principle above.

He believes this setup — the approach he calls "open, loosely chained, non-black box" — will be crucial for the future of democracy in the world. It transforms democracy so that citizens can utilize and adopt AI and digitalization to drive human benefit, as fast as commercial and financial-power institutions are able to utilize AI to empower themselves.

## Future scope: runtime environments for service production

**Standing:** Noted future direction attributed to Jan Eivind Danielsen. Not a
committed roadmap item. Not part of the Proposed deployment hypothesis, and
not a change to the charter. This is explicitly not being solved now.

Jan identified one of the last major pieces as the runtime environment that
actually produces governmental services in accordance with the governing rules
and requirements. These are real transaction systems, not just the graph or
simulations. The vision is that these runtime systems will become agentically
developed, operated and autonomous in the future, and that they will derive
their framework and how-tos from the Open Governance Lab setup (law graph,
forskrift graph, service catalog, simulations). The current work only creates
the foundation for the development scope of these runtime systems.

This sits nearest to charter **Lag 4 – Saksbehandling**, which the proposal
already marks as future: case-handling systems joined to the twin so rule
changes can be traced through to the systems that carry out the work. Noting
that direction here does not start Lag 4, and it does not add these runtime
systems to the pilot or to the current roadmap. Any future runtime that
handles citizens' cases processes personal data. It must have a lawful basis
under GDPR and follow data minimisation, and both the runtime and its case
data stay outside the national core, which remains structure-only.

## Concept: The system as a digital twin of governance

**Standing:** Jan Eivind Danielsen's concept and preference. Not a settled
architecture decision. Not part of the Proposed deployment hypothesis.

This is his framing:

- Jan draws on his experience at Cognite building industrial digital twins,
  where the focus is on honestly describing the as-is state plus planning new
  builds and modifications.
- He sees the Open Governance Lab work as the same pattern applied to
  governance: a digital twin of the real world (laws, regulations, services,
  budget, statistics) with simulations, projections, plans, what-ifs and
  impact analysis, always with humans in the loop.
- He references SimCity as the childhood intuition: the world as a system you
  can perturb, not a static rulebook.
- Jan read about the Habermas Machine (Tessler et al., Science, 2024), an AI mediator that drafts group statements from participants' opinions and critiques to help groups find common ground. DOI: [10.1126/science.adq2852](https://doi.org/10.1126/science.adq2852).
- Jan's principle from this: the Habermas-style deliberation layer must remain
  legible. Every preference signal and every convergence proposal must be
  visible and challengeable, because finding common ground can otherwise
  become manufacturing consent. This extends the existing "open, loosely chained, non-black box" principle from law to deliberation. See [Principle: Openness as counterweight and risk](#principle-openness-as-counterweight-and-risk).
