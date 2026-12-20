---
title: "The full running stack: open portal, API, search and simulations. Scope and architecture"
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
    note: "'run this whole stack in the cloud as an open portal for anyone to use'; 'simulation, forecasting and API towards other AI users'; 'the topic: full running stack with API, search and simulations'"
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
  - id: tbu-demografi
    title: "TBU: notat om den demografiske utviklingen, til konsultasjonsmøtet mars 2024"
    url: https://regjeringen.no/contentassets/aafaa6bc337844678eac38900ea2e04c/2024-mars/vedlegg-b-notat-fra-tbu-om-den-demografiske-utviklingen.pdf
    kind: government
    note: "method for the cost of population change in the kommune sector"
  - id: inntektssystemet
    title: "Regjeringen: Inntektssystemet for kommuner og fylkeskommuner, with Grønt hefte"
    url: https://www.regjeringen.no/no/tema/kommuner-og-regioner/kommuneokonomi/inntektssystemet-for-kommuner-og-fylkeskommuner/id2353961/
    kind: government
  - id: ks-prognosemodell
    title: "KS: prognosemodell for skatt og rammetilskudd"
    url: https://www.ks.no/fagomrader/okonomi/inntektssystemet/ks-prognosemodell-for-skatt-og-rammetilskudd/
    kind: independent
  - id: nb-sbert
    title: "National Library of Norway AI lab: NB-SBERT v2, model card"
    url: https://huggingface.co/NbAiLab/nb-sbert-v2-base/blob/main/README.md
    kind: government
  - id: hybrid-search
    title: "ParadeDB: Hybrid search in PostgreSQL"
    url: https://paradedb.com/blog/hybrid-search-in-postgresql-the-missing-manual
    kind: vendor
---

# The full running stack: open portal, API, search and simulations

The owner asked what it takes to run the whole stack in the cloud as an open portal for anyone, with an API for other AI users, search and simulations [owner-chat]. This document specifies that stack: what runs, what each part does, how the parts are checked, and in which order to build them. It is a proposal. Nothing in it is built.

It was written by the QA session, an AI. The research is a day's web search, not a study. What was not verified is listed at the end.

## The stack in one picture

```
 sources ──> scheduled build ──> build archive (files, immutable, versioned)
                │ hard checks            │
                │ fail = no publish      ▼
                                 serving database (one schema per build)
                                         │
        ┌───────────────┬────────────────┼─────────────────┬──────────────────┐
        ▼               ▼                ▼                 ▼                  ▼
   open portal      read API         search          simulation         tool server
   (web, CDN)       (HTTP/JSON)      (text + meaning)  (models, runs)    for AI agents

 review screen (login) ──> decisions ──> exported into the next build
```

Six parts run in production: the scheduled build, the serving database, the API, search, the simulation service and the portal. The tool server for AI agents is a thin layer over the API, search and simulation. The review screen is the only part with login.

## What exists today

From the repository on main [repo-main]:

- **Batch programs.** Connectors for Lovdata's packs, SSB, DFØ, Stortinget, regjeringen.no, Brønnøysund and the service catalogue, and joins between them. A person runs them. They write files and a manifest with checksums and hard checks.
- **One static page.** `site/index.html` reads one prebuilt file of about 1 MB.
- **Classes of statement.** Every link says whether a source states it (`asserted`), the project wrote it (`curated`) or a method suggests it (`suggested`), and whether anyone has reviewed it.
- **No server, no database in use, no API, no search, no login, no schedule.** The architecture note proposes PostgreSQL as the store with an RDF projection; the benchmark behind that choice is open as issue #37.
- **One forecast, and it is not a model.** The page multiplies today's share of users by SSB's population projection and marks the result as the project's estimate.
- **No simulation.** The page says it does not answer what a change costs.

## What others do, and what is taken from it

**Simulation of kommune economy has official methods, and they are open.**

- The technical calculation committee for kommune economy (TBU) estimates each year what population change costs the kommune sector. The method: average expenditure per resident in each age group, from the accounts of a base year, times the change in residents in that group from SSB's projection [tbu-demografi].
- The income system for kommuner distributes the general grant with a cost key built from sub-keys per sector and objective criteria. The ministry publishes the criteria data and the calculation for every kommune each year in "Grønt hefte" [inntektssystemet].
- KS offers kommuner a forecast model for tax and general grant built on the same documents [ks-prognosemodell].

The lesson: the first simulations should reproduce these published methods on open data, and prove it by matching the published figures. That is a simulation a reader can check. It does not depend on the project's own unreviewed links.

**Rules as code is another kind of model.** OpenFisca writes tax and benefit law as executable code and serves it through a JSON web API; it is licensed AGPL-3.0 [openfisca-joinup]. PolicyEngine builds on the same framework and splits its service in two: one that answers for a single household, and a separate one for effects on a whole population [policyengine-household-api]. HM Treasury has published a transparency record for its use of PolicyEngine [hmt-policyengine]. SSB's LOTTE model computes tax and transfers for persons for the Ministry of Finance and Stortinget [ssb-lotte]. These model what a household pays and receives [openfisca-docs]. The questions here are about services, kommuner and budget lines. The lesson taken is the split between cheap single answers and heavy runs, not the engine.

**Population projections come from SSB.** SSB projects the population with a national and a regional model, and says the kommune figures need not add up to the national figure [ssb-projections-how] [ssb-befinn-befreg]. The stack uses SSB's projections and alternatives as input. It builds no demography of its own.

**Search over text and meaning in one database.** A common pattern runs word search and vector search side by side in PostgreSQL and merges the two ranked lists by rank, not by score [hybrid-search]. The National Library of Norway publishes open Norwegian sentence-embedding models under Apache 2.0 [nb-sbert]. No test of them on legal text was found, so the project must measure search quality itself.

**Public data for AI agents.** The Model Context Protocol lets an AI agent call tools on a remote server over HTTP; authorization is built on OAuth 2.1 and is optional for a server [mcp-authorization] [mcp-streamable-http]. MET Norway documents an MCP server for its weather API [met-mcp]. data.norge.no offers an AI search over its catalogue [fdk-ai-search]. A tool server is now an ordinary way for a public data source to be reached.

**Universal design.** KS writes that the rules on universal design of ICT apply to private as well as public bodies [ks-uu]. The portal is built to WCAG 2.1 level AA from the start. Which rule binds the operator depends on who the operator is; that is not settled here.

## Principles every part keeps

1. **A figure never travels without its source.** Every answer carries where the figure came from, when it was fetched, which class of statement it is and whether it is reviewed. This holds for the portal, the API, search results, simulation results and the tool server.
2. **Publish only what passed.** A build that fails a hard check publishes nothing; the last good build stays up.
3. **Every answer names its build.** A result can be reproduced from the build id and the request.
4. **A simulation says what it is.** Every result names its model and version, lists inputs and assumptions, and says what the model leaves out. A model is published only after it has reproduced known figures.
5. **Unreviewed links are marked, and simulations do not use them.** Whether unreviewed links are shown at all is the owner's decision (below).
6. **No personal data.** The naming rule in the contract stands. No part serves data about named private persons, and no log ties a request to a person beyond what operation needs.
7. **Sources' own terms are kept.** Lovdata's packs are used; lovdata.no pages are not fetched by machine. Each source's licence is on the answer, with whether it is verified.

## Part 1: scheduled build

A job, nightly, in a container. It runs the connectors and joins in a fixed order, then the hard checks, then writes one build.

- **A build is a folder:** output files, manifests, checksums of every input. It is never changed after it is published. Builds are kept in object storage.
- **Publish on pass.** Any failed hard check stops publication and tells the operator. The serving database keeps the last good build.
- **Pins.** The Lovdata packs, pinned by hand today, are fetched by the job; their checksums and dates are recorded in the build.
- **What the build also makes:** the search index (Part 4) and the forecast tables (Part 5), so they share the build's id.

## Part 2: serving database

PostgreSQL. Each published build is loaded into its own schema, and a pointer names the current one. A switch of build is one change of the pointer, and going back is the same.

This is the store the architecture note proposes. The reason to take it now and not a file per build: search and stored simulation runs both need a database server, and one database is simpler to run than a file store plus a search engine plus a run store. The RDF projection in the architecture note is not needed for this stack and stays with issue #37.

- **Read-only for the API, search and simulation.** Only the loader writes build schemas.
- **Two small writable areas, outside the build schemas:** stored simulation runs, and the review decisions.

## Part 3: read API

A stateless HTTP service, described by an OpenAPI document.

**Resources.** Law, section, regulation, service, service type, user group, kommune and region period, budget line, Storting case and decision, statistics table. Ids are the ones the contract defines.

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

- `GET` only, apart from starting a simulation run.
- A link in an answer always carries its class and review status. A client cannot ask for them to be left out.
- `reviewed_only=true` leaves unreviewed curated links out.
- Open without a key for light use; a free key for more. Limits per key and per address.
- Versioned in the path (`/v1/`). A field is never removed within a version.
- Errors say what was wrong in one sentence and never guess an answer.

## Part 4: search

**What is searched.** Sections of law and regulations (title and text), services and service types, user groups, kommuner, budget lines, Storting cases, and SSB's list of tables.

**Three ways in, tried in this order:**

1. **A citation is looked up, not searched.** "helse- og omsorgstjenesteloven § 3-2", "hol § 3-2" or a date code goes straight to the section. The grammar for citations already exists in the law graph agent.
2. **Word search** with Norwegian stemming, over Bokmål and Nynorsk both.
3. **Search by meaning,** with a Norwegian sentence-embedding model run at build time, so a question in everyday words finds a section that uses the law's words.

Word search and meaning search are merged by rank [hybrid-search].

**Rules.**

- **Search returns records, not written answers.** Each hit is a record with its id, a snippet of the source text as written, and the envelope. The first version generates no text. An AI agent that calls search writes its own answer and has the sources in hand.
- **Filters:** kind of record, law, level of government, in force, reviewed only.
- **The index belongs to a build.** A search result names the build like any other answer.
- **Measured before release.** A test set of questions with known right answers, made by hand and kept outside the builder's reach, as the project already does for its readers. Publish the share of questions with a right answer among the first five hits. The embedding model has no published test on legal text [nb-sbert], so this measurement decides whether meaning search is switched on.

## Part 5: forecasts

Forecasts are made in the build and served as data.

- **First scope:** users of each service area per kommune for the years SSB's projection covers.
- **Method per figure, stated.** The first method is the one the page uses: today's share of users in an age band times projected residents in that band.
- **Back-test before publication.** Forecast a past year from data that existed five years before it, for every kommune, and publish the error beside the method. A method with no back-test is not published.
- **A range** from the back-test's errors and from SSB's alternative projections.
- **Regions over time.** Kommune codes changed in 2020 and 2024. Forecasts and back-tests use the region table from issue #5 (PR #98).
- **Label.** Every forecast is this project's estimate, never an SSB figure.

## Part 6: simulation service

A separate service, because a run costs more than a read.

**A registry of models.** Each model has an id, a version, a description of its method with its source, the inputs it takes, the tables it reads, what it leaves out, and its validation: the published figures it was held against and how close it came. A model without validation is not listed.

**A run.** A client sends a model id, a version and parameters. The service reads one build, computes, and returns the result with every input and assumption. The same request on the same build gives the same result. A run can be stored and then has an address; by default it is not stored.

**The first four models, in the order to build them:**

| Model | Question | Method and source | Validated against |
|---|---|---|---|
| A. Cost of population change | If the residents of a kommune change as in a named projection, or by x in an age band, what does it cost per sector? | TBU's method: expenditure per resident by age group from KOSTRA accounts, times the change [tbu-demografi] | TBU's own published totals for the sector |
| B. General grant | What does a kommune get in general grant when its criteria or the cost key change? | The income system's published calculation [inntektssystemet] | The ministry's figure for every kommune in Grønt hefte |
| C. Demand for services | How many users of each service area under each of SSB's alternatives? | The forecast method of Part 5 with other inputs | The back-test of Part 5 |
| D. What rests on a section | Which services, user groups, kommuner and budget lines rest on a section of law, and how large are they? | A count over reviewed links. A lookup, not a prediction | Hand-worked cases |

Models A, B and C rest on published methods and open figures. They do not need the project's own links. Model D uses links, and only reviewed ones: where a needed link is unreviewed, the answer says so and gives no figure.

**What the service is not.** It does not model how people or kommuner react to a change. It does not compute what a household receives. It does not say what a change in law will cost; Model D says what is in reach of a section, and that is all.

**What must exist first.**

- For A and C: KOSTRA accounts per function and age group as data in the build, and the region table (PR #98).
- For B: a connector for the criteria data and cost key of Grønt hefte. It does not exist.
- For D: accepted service types (issue #94), the mapping from transfer posts to KOSTRA functions (issue #14; PR #105 lists the posts and says the mapping is not done), and the review path (issue #96).

## Part 7: open portal

A web application over the API, search and simulation. No login.

- **Find:** one search box (Part 4).
- **Read:** a page per section, regulation, service type, kommune and budget line, each built from the API and each showing its sources.
- **Try:** a page per simulation model, with its method, its validation and a form for the parameters. A result page lists inputs and assumptions and has an address when stored.
- **On every view:** what this is, that it is not legal advice, the date of the data, and how to report an error.
- Norwegian first. WCAG 2.1 AA.

## Part 8: tool server for AI agents

A thin MCP layer over Parts 3, 4 and 6, over HTTP. Open for reading, with rate limits.

**First tools.** `search`, `get_section` (with regulations under it and services that rest on it), `get_kommune`, `get_service_type`, `get_budget_line`, `get_region_history`, `search_tables`, `list_models`, `run_model`.

- Each tool returns the envelope.
- Each tool description says what the data cannot answer.
- `run_model` returns the model's own statement of what it leaves out, in the same object as the figures.

## Part 9: review screen

The only part with login and writes. A reviewer accepts or rejects curated proposals; a decision records who decided, in what role and when, and is exported into the next build. This is issue #96.

## Hosting and operation

- A provider with a region in the EEA: object storage, a managed PostgreSQL, a container service with scheduled jobs, a CDN.
- Three small services always on (API, search within the API, simulation), one scheduled job, one database.
- Monitoring: that the nightly build ran and what it published; errors and response times; simulation runs per model.
- An operator: a named body that owns the address, the hosting account, incidents and corrections.
- Licences: DFØ's file, Brønnøysund's API, SSB's classifications and the KOSTRA guide are recorded as unverified in the repository. Decide per source: publish, publish with the mark, or wait.

## Order of building

Each step leaves something that runs.

1. Scheduled build with publish-on-pass, and the build archive.
2. Serving database and loader.
3. Read API v1 with the envelope.
4. Search: citation lookup and word search first; meaning search when the measurement supports it.
5. Portal: find and read.
6. Tool server over API and search.
7. Simulation service with Model A, then C, then B.
8. Portal: try. Tool `run_model`.
9. Review screen, then Model D.

Issues are not opened by this document; opening them is the owner's call.

## Acceptance criteria

**Build and database**
- A build runs on a schedule with no person involved and publishes only when all hard checks pass. A failed build leaves the last good one up and tells the operator.
- Switching to a build and back is one step and is tested.

**API**
- Every resource can be read by id; every answer has the envelope.
- A test proves no route returns a link without class and review status.
- The same request on the same build gives the same bytes.

**Search**
- A citation in any of the written forms the test set holds goes to the right section.
- The share of test questions with a right answer in the first five hits is published, for word search alone and for the merged search. QA holds the test set.
- No search result is generated text.

**Simulation**
- Model A reproduces TBU's published sector total for at least two years within a stated margin, and the margin is published.
- Model B reproduces the ministry's general grant for every kommune in one year's Grønt hefte within a stated margin.
- Model C carries the back-test of Part 5.
- Model D returns no figure when a needed link is unreviewed, and a test proves it.
- Every result carries model id, version, build, inputs, assumptions and what is left out. The same request on the same build gives the same result.

**Portal and tool server**
- An agent using only the tool server can answer "which services rest on helse- og omsorgstjenesteloven § 3-2, and what does Model A say for a named kommune under SSB's main alternative", and the answer carries its sources.
- The portal passes a WCAG 2.1 AA check.

## Decisions for the owner

1. **Unreviewed links:** shown and marked, or held back until reviewed. **Decided 20 December 2026: shown and marked, with the term "Ikke validert".**
2. **Who reviews** (issue #96), and whether a reviewer's name is published.
3. **Who operates** the service.
4. **Which sources may be public** before their licence is verified.
5. **Keys:** open without a key, or a key for every use.
6. **Written answers:** this document says search returns records and no generated text. Say if the portal itself should also write answers; that is a larger product with its own risks.
7. **Which simulation comes first.** This document says A (cost of population change), because its method is published and its data is closest to hand.

## Risks

- **False precision.** A simulation figure reads as a fact. The counter is validation against published figures before a model is listed, and assumptions on every answer.
- **A model that drifts.** The ministry changes the cost key; TBU changes its base year. Each model's validation runs in the nightly build and a model that no longer matches is taken off the list.
- **Caveats lost downstream.** An AI agent may quote a figure and drop the caveats. Putting them in the same object as the figure makes that harder; it does not make it impossible.
- **Search that sounds right.** Meaning search can rank a plausible wrong section first. That is why it is measured before it is switched on, and why search returns the source text and not a summary.
- **A source changes its terms or its format.** The build fails closed; the portal goes stale and says so.
- **Cost of open access.** Rate limits and keys from the first day; simulation runs have their own, lower limit.

## What was not verified

- The research is web searches of 19 December 2026. Sources were read as search summaries, not in full.
- That the data Models A and B need is open in the detail they need: KOSTRA accounts by age group, and Grønt hefte's criteria data in a form a program can read.
- TBU's method in full; the committee's notes were read as summaries.
- Which universal-design rule binds this service; the KS page is a secondary source.
- Norwegian stemming in PostgreSQL for both written forms, and the embedding model on legal text. Neither was tried.
- Whether Digdir has a REST API profile the API should follow. None was found.
- Hosting cost. No estimate was made.
- No lawyer, economist or domain expert has read this document.
