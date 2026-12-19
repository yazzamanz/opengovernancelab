---
title: "Open portal, API for people and AI users, forecasting and simulation: scope and architecture"
type: design
date: 2026-12-19
status: proposed
source: "chat with the owner on 19 Dec 2026, and web research the same day by the QA session (AI)"
related:
  issues: [5, 14, 17, 18, 37, 94, 96, 100]
  prs: [95, 98, 105]
depends_on: "the owner's decisions listed at the end; issue #96 (who reviews); issue #37 (store)"
sources:
  - id: owner-chat
    title: "The owner's two questions in chat, 19 Dec 2026"
    url: https://github.com/yazzamanz/opengovernancelab
    kind: owner
    note: "'run this whole stack in the cloud as an open portal for anyone to use' and 'simulation, forecasting and API towards other AI users'"
  - id: repo-main
    title: "This repository on main dcb90ed"
    url: https://github.com/yazzamanz/opengovernancelab/tree/main
    kind: owner
    note: "site/README.md, docs/architecture.md, docs/contract/CONTRACT.md"
  - id: openfisca-docs
    title: OpenFisca documentation
    url: https://openfisca.readthedocs.io/
    kind: independent
  - id: openfisca-joinup
    title: "OpenFisca on Interoperable Europe"
    url: https://interoperable-europe.ec.europa.eu/collection/joinup/solution/openfisca
    kind: government
    note: "licence AGPL-3.0; JSON web API and Python API"
  - id: policyengine-household-api
    title: PolicyEngine household API documentation
    url: https://policyengine.github.io/policyengine-household-api/
    kind: independent
  - id: hmt-policyengine
    title: "HM Treasury: modelling with PolicyEngine, algorithmic transparency record"
    url: https://www.gov.uk/algorithmic-transparency-records/hmt-modelling-policy-engine
    kind: government
  - id: mcp-authorization
    title: "Model Context Protocol specification: authorization"
    url: https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization
    kind: independent
  - id: mcp-streamable-http
    title: "Model Context Protocol specification: Streamable HTTP transport"
    url: https://modelcontextprotocol.io/specification/latest/basic/transports/streamable-http
    kind: independent
  - id: met-mcp
    title: "MET Norway web API: MCP documentation"
    url: https://webapi.met.no/mcp-docs/usage
    kind: government
  - id: fdk-ai-search
    title: "data.norge.no: AI search"
    url: https://data.norge.no/en/docs/finding-data/ai-search
    kind: government
  - id: ssb-projections-how
    title: "SSB: Slik lager SSB befolkningsframskrivinger"
    url: https://www.ssb.no/befolkning/befolkningsframskrivinger/artikler/slik-lager-ssb-befolkningsframskrivinger
    kind: government
  - id: ssb-befinn-befreg
    title: "SSB Notater 2014/23: Dokumentasjon av modellene BEFINN og BEFREG"
    url: https://www.ssb.no/befolkning/artikler-og-publikasjoner/befolkningsframskrivingene
    kind: government
  - id: ssb-lotte
    title: "SSB: Skatteberegningsmodellen LOTTE"
    url: https://www.ssb.no/forskning/arbeidsmarked-og-skatt/skatteberegningsmodellen-lotte
    kind: government
  - id: ks-uu
    title: "KS: Universell utforming av IKT-løsninger"
    url: https://www.ks.no/fagomrader/digitalisering/universell-utforming/universell-utforming-av-ikt-losninger/
    kind: independent
---

# Open portal, API for people and AI users, forecasting and simulation: scope and architecture

The owner asked two things on 19 December 2026: what it takes to run the whole stack in the cloud as an open portal for anyone, and what it takes to add simulation, forecasting and an API for other AI users [owner-chat]. This document answers with a recommended scope, an architecture and acceptance criteria. It is a proposal. Nothing in it is built.

It was written by the QA session, an AI. The research is a day's web search, not a study. What was not verified is listed at the end.

## Recommendation in short

Build in four stages, each useful alone, each a condition for the next.

| Stage | What people get | Main new part |
|---|---|---|
| 0. Published data | The page that exists, always current, on a public address | A scheduled build that publishes only when every check passes |
| 1. Read API | The same data for programs and AI agents, with its source on every answer | A read-only API and a tool server for agents |
| 2. Forecasts | Figures for coming years, each with a stated method and a tested error | A small forecast module with back-tests |
| 3. Scenarios | "What if this changes" for a named set of questions | A scenario module that only uses reviewed links |

**Do not start with simulation.** It rests on links the project has not reviewed yet, and a simulation over unreviewed links gives figures that look exact and are not.

**Do not adopt a rules-as-code engine now.** OpenFisca and PolicyEngine model what a household pays and receives under tax and benefit rules [openfisca-docs] [policyengine-household-api]. The questions here are about services, kommuner and budget lines in aggregate. That is another kind of model. The engines are worth a second look if the project later models benefits per household.

## What exists today

From the repository on main [repo-main]:

- **Batch programs.** Connectors for Lovdata's packs, SSB, DFØ, Stortinget, regjeringen.no, Brønnøysund and the service catalogue, and joins between them. A person runs them. They write files and a manifest with checksums and hard checks.
- **One static page.** `site/index.html` reads one prebuilt file of about 1 MB.
- **Classes of statement.** Every link says whether a source states it (`asserted`), the project wrote it (`curated`) or a method suggests it (`suggested`), and whether anyone has reviewed it.
- **No server, no database in use, no API, no login, no schedule.** The architecture note proposes PostgreSQL as the store with an RDF projection; the benchmark behind that choice is open as issue #37.
- **One forecast, and it is not a model.** The page multiplies today's share of users by SSB's population projection and marks the result as the project's estimate.
- **No simulation.** The page says it does not answer what a change costs.

## What others do

**Rules as code.** OpenFisca writes tax and benefit law as executable code and serves it through a JSON web API; it is licensed AGPL-3.0 [openfisca-joinup]. PolicyEngine builds on the same framework. It splits its service in two: a household API that answers for one household at one point in time, and a separate service for effects on a whole population [policyengine-household-api]. HM Treasury has published a transparency record for its use of PolicyEngine in modelling [hmt-policyengine]. The lesson taken here is the split, not the engine: cheap single answers and heavy population runs are different services with different limits.

**Official models in Norway.** SSB projects the population with a national model and a regional one, and says the kommune figures do not have to add up to the national figure [ssb-projections-how]. The models are documented [ssb-befinn-befreg]. SSB's LOTTE model computes tax and transfers for persons for the Ministry of Finance and Stortinget [ssb-lotte]. The lesson: the project should use SSB's projections as input and say so, not build its own demography.

**Public data for AI agents.** The Model Context Protocol lets an AI agent call tools on a remote server over HTTP. Its authorization is built on OAuth 2.1 and is optional for a server [mcp-authorization] [mcp-streamable-http]. MET Norway documents an MCP server for its weather API [met-mcp]. data.norge.no offers an AI search over its catalogue [fdk-ai-search]. The lesson: a tool server for agents is now an ordinary way for a public data source to be reached, and it can be open for reading.

**Universal design.** KS writes that the rules on universal design of ICT apply to private as well as public bodies [ks-uu]. The project should build the portal to WCAG 2.1 level AA from the start. Which rule binds the operator depends on who the operator is; this is not settled here.

## Principles the build must keep

1. **A figure never travels without its source.** Every answer carries where the figure came from, when it was fetched, which class of statement it is and whether it is reviewed. This holds for the page, the API and the tool server alike.
2. **Publish only what passed.** A build that fails a hard check publishes nothing; the last good build stays up.
3. **Every answer names its build.** A result can be reproduced from the build id and the request.
4. **Unreviewed is marked, or held back.** Which of the two is the owner's decision (below). The default in this document is: served, marked, and never used by forecasts or scenarios.
5. **No personal data.** The naming rule in the contract stands. The API serves no data about named private persons, and the service keeps no log that ties a request to a person beyond what operation needs.
6. **Sources' own terms are kept.** Lovdata's packs are used; lovdata.no pages are not fetched by machine. Each source's licence is on the answer, with whether it is verified.

## Architecture

```
 sources ──> scheduled build ──> build store (immutable, versioned)
                │                      │
                │ hard checks          ├──> static portal (CDN)
                │ fail = no publish    ├──> read API ──> tool server for AI agents
                                       ├──> forecast module (reads build, writes forecast tables into next build)
                                       └──> scenario service (reads build + accepted links only)

 review screen (login) ──> decisions store ──> exported into the next build
```

**Scheduled build.** A job, nightly, that runs the connectors and joins in a fixed order, then the hard checks, then writes one build. It runs in a container on a schedule. It needs no server of its own. Inputs that are pinned by hand today (the Lovdata packs) are fetched by the job and their checksums recorded.

**Build store.** One build is a folder: the output files, their manifests, and one database file made from them for querying. A build is never changed after it is published. The recommendation is a file database (SQLite or DuckDB) per build, kept in object storage. It is the simplest thing that serves a read-only API, it makes every answer reproducible, and it costs almost nothing. PostgreSQL with an RDF projection, as the architecture note proposes, becomes right when live queries over the whole law graph or writes are needed; that is the decision issue #37 is for.

**Static portal.** The existing page, split so it loads data per law and per kommune instead of one file. Served from a CDN. No login.

**Read API.** A small stateless service in a container that opens the current build's database file read-only. It scales by running more copies. It is described by an OpenAPI document.

**Tool server for AI agents.** A thin layer over the read API that offers the same reads as MCP tools over HTTP. Open for reading, with rate limits. No tool writes.

**Forecast module.** Runs inside the scheduled build. It writes forecast tables into the build, so the API serves forecasts like any other data.

**Scenario service.** A separate service from the read API, because a scenario costs more to compute. It takes a named scenario type and parameters, reads one build, and returns a result with every assumption listed. Stateless: the same request on the same build gives the same answer.

**Review screen and decisions store.** The only part with login and writes. A reviewer accepts or rejects curated proposals; decisions are kept with who decided, in what role and when, and are exported into the next build. This is issue #96.

**Hosting.** Any provider with a region in the EEA, object storage, a container service with scheduled jobs, and a CDN. No part of stages 0 to 2 needs a machine that is always on, apart from the API containers.

## Stage 1: the read API

**Resources.** Law, section, regulation, service, service type, user group, kommune and region period, budget line, Storting case and decision, statistics table. Ids are the ones the contract already defines.

**Every answer has this envelope:**

```json
{
  "data": { },
  "build": { "id": "2026-12-20T02:00Z", "law_data_as_of": "2026-12-19" },
  "provenance": [
    { "source": "ssb", "retrieved_at": "…", "licence": "CC-BY-4.0", "licence_verified": false, "attribution": "Kilde: Statistisk sentralbyrå" }
  ],
  "statements": { "link_class": "curated", "review_status": "unreviewed" },
  "caveats": [ "Users are counted where the service is, residents where they live." ]
}
```

**Rules.**

- Read-only. `GET` only.
- A link in an answer always carries its class and review status. A client cannot ask for them to be left out.
- A parameter `reviewed_only=true` leaves unreviewed curated links out.
- Open without a key for light use; a free key for more. Limits are per key and per address.
- Versioned in the path (`/v1/`). A field is never removed within a version.
- Errors say what was wrong in one sentence and never guess an answer.

**Tools for agents (first set).** `find_section`, `get_section` (with regulations under it and services that rest on it), `get_kommune` (residents, users, projection), `get_service_type`, `get_budget_line`, `get_region_history`, `search_tables`. Each returns the same envelope. Each tool description says what the data cannot answer.

## Stage 2: forecasting

**Scope of the first version.** Users of a service area per kommune for the years SSB's projection covers. Nothing else.

**Method.** State it per figure. The first method is the one the page already uses (today's share of users in an age band times projected residents in that band), named as such. A better method replaces it only when it wins the back-test.

**Rules.**

- **Back-test before publication.** Forecast a past year from data that existed five years before it, for every kommune, and publish the error beside the method. A method with no back-test is not published.
- **Show a range**, from the back-test's errors and from SSB's alternative projections.
- **Regions over time.** Kommune codes changed in 2020 and 2024. Forecasts and back-tests use the region table from issue #5 (PR #98); without it no series lines up.
- **Label.** Every forecast is marked as this project's estimate, never as an SSB figure.

## Stage 3: scenarios

**Scope of the first version.** Three named questions, each answered from published tables and reviewed links only:

1. **A population change:** if the residents in an age band in a kommune change by x, how do users of each service area change, at today's rates?
2. **A grant change:** if a state transfer post changes by x, which kommuner and which service areas does it reach, by the reviewed links from post to function?
3. **A section in play:** which services, user groups, kommuner and budget lines rest on a given section of law? This is a lookup with counts, not a prediction.

**What it is not.** It does not model how people or kommuner react. It does not compute what a household receives. It does not say what a change in law will cost.

**Rules.**

- A scenario uses a link only when a reviewer has accepted it. If a question needs a link that is unreviewed, the answer says so and gives no figure.
- Every result lists its inputs, its assumptions, the build, and what it leaves out.
- Results are not stored by default. A stored result has an address and can be rerun.

**What must exist first.** Accepted service types (issue #94), the mapping from transfer posts to KOSTRA functions (issue #14; PR #105 lists the posts and says the mapping is not done), costs per service from KOSTRA, and the review path (issue #96).

## Before anything is public

- **An operator.** A named body that owns the address, the hosting account, incidents and corrections.
- **Licences.** DFØ's file, Brønnøysund's API, SSB's classifications and the KOSTRA guide are recorded as unverified in the repository. Decide per source: publish, publish with the mark, or wait.
- **A statement on every view:** what this is, that it is not legal advice, the date of the data, and how to report an error.
- **Universal design** to WCAG 2.1 AA, and Norwegian as the first language.
- **Monitoring:** that the nightly build ran, what it published, and API errors.

## Acceptance criteria

**Stage 0**
- A build runs on a schedule with no person involved and publishes only when all hard checks pass. A failed build leaves the last good one up and tells the operator.
- The page states the build and the date of the law data.

**Stage 1**
- Every resource above can be read by id; every answer has the envelope.
- A test proves no route returns a link without class and review status.
- The same request on the same build gives the same bytes.
- An agent can use the tool server to answer "which services rest on helse- og omsorgstjenesteloven § 3-2, and how many use them in a named kommune" and the answer carries its sources.

**Stage 2**
- A back-test for every published method, with the error per kommune size group, in the repository.
- QA reproduces the back-test from the build.

**Stage 3**
- Each of the three scenario types has a test with a hand-worked answer.
- A scenario that needs an unreviewed link returns no figure, and a test proves it.

## Decisions for the owner

1. **Unreviewed data in the API:** served and marked (this document's default), or held back until reviewed.
2. **Who reviews** (issue #96), and whether a reviewer's name is published.
3. **Who operates** the service.
4. **Which sources may be public** before their licence is verified.
5. **Keys:** open without a key, or a key for every use.
6. **The store:** a file database per build now (this document), or PostgreSQL from the start (issue #37).

## Work this would become

Issues are not opened by this document; opening them is the owner's call. In order:

1. Scheduled build with publish-on-pass (stage 0).
2. Build store and the per-build database.
3. Read API v1 with the envelope and its tests.
4. Tool server for agents.
5. Portal split per law and kommune.
6. Forecast module with back-test.
7. Review screen (issue #96).
8. Scenario service, one scenario type at a time.

## Risks

- **False precision.** A scenario figure reads as a fact. The rules above (reviewed links only, assumptions on every answer) are the counter.
- **Caveats lost downstream.** An AI agent may quote a figure and drop the caveats. Putting them in the same object as the figure makes that harder; it does not make it impossible.
- **A source changes its terms or its format.** The build fails closed; the portal goes stale and says so.
- **Cost of open access.** Rate limits and keys from the first day.

## What was not verified

- The research is web searches of 19 December 2026. Sources were read as search summaries, not in full.
- Which universal-design rule binds this service; the KS page is a secondary source.
- Whether Digdir has a REST API profile the API should follow. None was found.
- That OpenFisca's web API is maintained as described; one listing calls a related repository deprecated.
- Hosting cost. No estimate was made.
- No lawyer and no domain expert has read this document.
