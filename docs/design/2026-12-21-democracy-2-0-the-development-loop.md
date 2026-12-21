---
title: "Democracy 2.0: the development loop and the governance twin, and where this repository stands in it"
type: design
date: 2026-12-21
status: proposed
source: "the owner's deck, six slides shared in chat with the builder session on 21 Dec 2026 ('this is my deck and the idea behind the whole initiative'); written down by the builder session (AI). The words in quotation marks are the slides'; the mapping to this repository is the builder's."
related:
  issues: [121, 125, 147, 151, 152, 153, 157, 159, 160, 161, 162, 165, 185, 191]
  prs: [192]
---

# Democracy 2.0: the development loop and the governance twin

This note records the intent behind Open Governance Lab, as the owner's deck states it, so that every session and every contributor builds toward the same thing. Section 1 restates the deck. Section 2 says what of it this repository already holds, what comes next, and in what order. Section 3 says where the deck goes further than the project's rules allow today; those points are the owner's to decide, and until then the rules in `AGENTS.md` stand.

## 1. The intent, as the deck states it

### Why: the future is a choice

The deck names six drivers of today's societal change, all accelerated by AI:
- LLM models ("superhuman intelligence through AI models");
- agentic systems development ("AI-based autonomous systems that manage and improve themselves");
- AI-built software;
- data center abundance;
- robotics and gigafactories ("automated, integrated mass production brings down manual labor costs");
- energy production.

The same drivers can lead to two outcomes. One is "AI for the rich": IP owned by the few, closed AI and software, surveillance, authoritarian control, unregulated capitalism and social inequality, with basic needs for sale. The other is "AI for society": open-source software, regulated AI uses, cooperation and equity, sustainability, democratic sharing and care. "The future is a choice", and the vote is "for our future".

The deck's path to the second outcome is "decentralized and open", not "centralized and closed":
- global distributed pre-training;
- open-source foundational weights;
- shared, CERN-style lithography;
- cheap, local "model-on-a-chip".

The ends of that path are local sovereignty, affordable access and sustainable innovation. The question is "How do we democratize intelligence?"

The deck sets this against Maslow's hierarchy of needs. Satisfaction rises steeply while basic and safety needs are met: "food on the table, roof over your head", and "remove daily financial anxiety". It flattens above them. The goal is that everyone's foundation is secured.

### What: guaranteed basic services, self-reinforcing

"Democracy must keep pace to harness AI for the people's benefit." The deck lists guaranteed basic services that reinforce each other:
- capsule house (a smart home that meets many basic needs);
- personal AI ("your private AI assistant, runs locally … share selected data anonymously to improve the world");
- **open governance** ("open democratic processes that continuously improve society and make better use of resources");
- health;
- education and research;
- food;
- mobility;
- energy.

This repository is the **open governance** service.

### How: the development loop (Democracy 2.0)

"How laws, regulations and services can be improved." Six steps, run as continuous improvement: "the next round starts with evidence, not opinion".

1. **Propose.** "Citizens, municipalities, agencies. The Habermas Machine interprets and aggregates wishes and needs from anonymous telemetry and proposals."
2. **Simulate.** "Continuous simulation where new proposals, existing rules and services are tested against goals to find optimal setpoints."
3. **Involve.** "Consultation 2.0: discourse on goals and alternative setpoints. Goal: understanding, iteration, and updating input to the Habermas Machine."
4. **Decide.** "Parliament & municipal councils. Always human; perhaps a more direct democracy over time?"
5. **Implement.** "The change enters the law graph; affected services are auto-notified (CPSV), new services are built and launched."
6. **Measure.** "Open telemetry: Did it work? What do people think? Can it be improved? The simulators' precision is scored against reality and calibrated."

### On what: the governance twin

"Each step above reads from, and writes back to, the same open twin." The twin has three parts:
- **The law graph:** "laws, regulations, preparatory works and rulings as a single temporal knowledge graph, ELI-linked to the EU/EEA".
- **Consequence:** "Statistics Norway (SSB) and KOSTRA linked to the graph; consequences become computable, assumptions verifiable".
- **Services:** "every service & the state budget linked to its legal basis via CPSV-AP-NO, auto-notified the moment the law changes".

"The regulations don't just become readable; they become operational."

### With what: how it is built

The pilot slide says "It's possible to pilot this and find out now whether it works", and names six principles:
- **open AI models:** open weights, no licences to external providers for the runtime;
- **system development with AI agents:** AI-based autonomous systems that manage and improve themselves, run by a cross-disciplinary team;
- **AI-built software:** open source under Apache-2.0, so others can build on it, adopt it and join;
- **data centres:** the state's own, for local control;
- **open governance:** "all business logic: laws, regulations, services, the state budget, Statistics Norway (SSB), all simulations, and all code are openly available, for verification and bug hunting via bug bounties";
- **clean energy:** Norwegian clean energy in standalone digital infrastructure.

## 2. Where this repository stands in the loop

| Part of the deck | In the build today | Next, in order |
| --- | --- | --- |
| **Twin: law graph** | Every current law and central regulation from Lovdata's open packs, with sections, chapters, references (a link to a chapter lands on the chapter, PR 184), EU acts named in them (`eu_act_mention`), where each act came from in Norsk Lovtidend (`act_origin`) and which sections changed (`section_change`) | rundskriv and lovkommentarer per section, Helsedirektoratet first (#152, #191 step 4); forarbeider per section (#151); rulings as counts only (#153) |
| **Twin: consequence** | SSB's KOSTRA accounts and users for seven service areas (`service_area_cost`); the whole country's spending on every KOSTRA function next to the service types (`kostra_function`, PR 192) | every function with users and cost per kommune (#147); state transfers and the state budget (#14, #10, #12) |
| **Twin: services** | 49 draft service types read from the law ("Ikke validert"); reporting forms from Oppgaveregisteret with their stated legal bases; the services in Felles datakatalog | more kommune service types, largest spending first (#191 step 2, #9); the requirements of each service: the rest of the law, its regulations, rundskriv and veiledere (#191 step 3, #157) |
| **1 Propose** | readers' reports and suggestions through the portal's form, turned into issues (label `feedback`) | the portal as the place to propose, by task and with the role as a lens (#159, #185) |
| **2 Simulate** | SSB's population projection carried forward at unchanged cost per resident (`service_area_forecast_kommune`), marked as the project's arithmetic | what a change to a section touches: services, forms, duties, cost (#161, the Utreder's stepwise case) |
| **3 Involve** | the weekly read of regjeringen.no's consultations (PR 148) | consultation to vote as one trace (#121); the høringsinstans view (#162) |
| **4 Decide** | Stortinget's law cases, decisions and vote counts (`storting_case`, `storting_vote`) | the same for municipal councils, when an open source exists |
| **5 Implement** | `changed_section`: what rests on a section the last change touched | notice to the services that rest on a changed section, in CPSV-AP-NO, as a feed (#165) |
| **6 Measure** | the build's own checks and the comparison with the live build | outcome figures per service from SSB over time, set against the change that preceded them |
| **With what** | Apache-2.0; built by AI sessions (a builder and a QA session) with the owner; every source, table, check and line of code open; a reader can report an error from any page | open models and local hosting are the owner's choices of infrastructure; nothing here depends on a closed model at run time |

The order of work follows the twin. The loop's later steps can only be as good as the graph, the consequence and the services beneath them. So the build first makes the twin whole for the services where the most money and the most people are: #191, largest spending first. Then it adds the steps of the loop that read from it.

## 3. Where the deck goes further than the rules of today

These are not refusals. They are the points where the deck describes a later stage than the project's rules allowed when this note was written, and each needs the owner's decision and a change to `AGENTS.md` before any code does it. The first has since been decided (PR 203).

- **The Habermas Machine (steps 1 and 3)** "interprets and aggregates wishes and needs". The owner opened rule 4 for this on 21 Dec 2026 (PR 203): a model may propose and summarise, but always openly, and never decide. The page marks AI text where it stands ("Forslag fra KI", "Oppsummert av KI") with the model and the date. The data carries `generated_by` and `review_status: unreviewed`, held by a hard check. Every claim links to what it rests on, a summary of many voices keeps minority positions visible, and a model's score or ranking is never mixed with a measured count. What is still to build: a summary step with that mark and check, and the input to summarise (the feedback form's reports are the first candidate).
- **Optimal setpoints and scored simulators (steps 2 and 6)** rank alternatives and score precision. Today the build shows counts and SSB's own figures side by side, each with its source, and makes no score.
- **Telemetry and "what people think" (steps 1 and 6)** means data about people. Rule 3 names no private person. Anonymous telemetry would need its own design for consent, aggregation and storage before it is collected.
- **The pilot slide's mock-up** shows claims the product does not make: a public body's name, a certification, "synchronised" and an agent precision figure. Rule 5 keeps them off the portal until each is true. The README already says the strategy document is a proposal to Digdir and not issued or endorsed by Digdir.
- **Open models and state data centres** are about where the project runs, not what the code does. The code calls no model at run time today, which keeps that choice open.
