---
title: "Personas and high-quality decisions: what they are measured on, what the reports ask for, and what our pages must become"
type: research
date: 2026-12-22
status: proposed
source: "the owner's request in chat on 22 Dec 2026 (study the personas, their measures and what the reports ask of them; test the pages; propose improvements; understand high-quality decisions). Published sources and a walk of the live site, by the UI session (AI, Claude; the commits name the model). No interviews."
related:
  issues: [460, 461, 462, 463, 464, 465, 466, 467, 468, 469, 470, 307, 409]
  prs: [413, 444, 451]
---

# Our pages inform; they do not yet help anyone decide

**The answer in short.** The reports agree on one weak point: decisions are prepared with one course only. We hold what a better decision needs (the law, the cost, the population, the changes), but we show it as lists. The next step is a surface built round the decision: the question, "as today" and other real courses, compared on the same points, with the law's demands beside each, and a note to take to the meeting.

This note adds to [the persona research of 21 December](2026-12-21-personas-and-interaction-ideas.md), which has the needs and the ranking. New here: what each is measured on, the newest reports, the test of the pages, and what a good decision takes. **(read)** means that a passage was read in the source, **(snippet)** that only a search summary was seen. *Inference* is ours.

## What the reports say

- **Kommune case papers.** KS had over 21,000 papers from 229 kommuner scored by a model, and asked 116 kommunedirektører. 67.4 % of the papers discuss no alternatives. 1.6 % treat alternatives and consequences well. Over 40 % do not cover the relevant facts well. Still, 86 % of the kommunedirektører are content with the quality. In large kommuner half name "the decision was made before the paper was written" as a main obstacle. ([KS, October 2025](https://www.ks.no/contentassets/bd71989eb9e44b89b86f3a6452c887b4/FoUSaksframleggInnsiktsrapport311025.pdf), read)
- **State consultations.** 65 % of 34 cases from 2023 do not answer the demand to assess alternatives. The two main reasons are short deadlines and political direction. 15 % had less than the six weeks that is the minimum. The sample is small. ([DFØ 2025:1](https://dfo.no/sites/default/files/2025-03/dfo-rapport-2025-1-tilfredsstiller-statlige-utredninger-utredningsinstruksens-krav-uu.pdf), read)
- **Care for older people.** Riksrevisjonen, June 2026: the services are "i liten grad" sized for more older people. 40 % of kommuner have lowered the level. Kommuner have "i liten grad" calculated what they will need. The criticism is aimed at the ministry. ([Dokument 3:16 (2025–2026)](https://www.riksrevisjonen.no/rapporter-mappe/no-2025-2026/undersoking-av-kommunale-helse--og-omsorgstenester-til-eldre/), read)
- **The state's use of money.** Ministries lack systematic knowledge of what resources give in results. The legal steering of kommuner "is extensive and has increased over time", and nobody weighs the whole. ([Dokument 3:15 (2025–2026)](https://www.riksrevisjonen.no/en/reports2/en-2025-2026/the-authorities-efforts-to-ensure-efficient-use-of-resources-in-the-public-sector/), read)
- **Supervision.** 70 % of kommune respondents call the time spent a heavy burden; 84 % say that finding documents takes much time. ([DFØ 2024:14](https://regjeringen.no/contentassets/2f9081d769f64a899f8904a266805482/rapport-statlig-tilsyn-med-kommunene121224siste.pdf), read)

## Who they are, what they are measured on, and what they need from us

| Persona | Measured on | What goes wrong | What they need |
|---|---|---|---|
| **Kommunedirektør, økonomisjef** | Keeping within the budget; sick leave (Lier 2018: under 5 %); plans delivered; three to five yearly targets that can be checked (Rødøy 2023). Net operating result: advised level 1.75 %; 119 of 357 kommuner were below zero in 2025 (counted in SSB's table 12134, kommunekonsern). The law: cases must be "forsvarlig utredet" | One course in the paper; future need not calculated; small staff | The decision, the courses, what the law leaves open, a note |
| **Service leader** | The same targets one level down; supervision findings | Kommuner have lowered the level of care and calculated little of what they will need (Riksrevisjonen, above) | Staff ahead, duties, what changed |
| **Elected member, kontrollutvalg** *(not among our roles)* | No formal measure found | Late papers, one-sided papers, little about anything but money | Which questions to ask |
| **Utreder** | The six questions of utredningsinstruksen; the ministry's deadline | One measure studied; negative effects mostly missing | Who is hit, alternatives, burden on kommuner |
| **Høringsinstans** | Answering in time | Under six weeks in 15 % of cases | Early warning, who is hit, what it became |
| **Stortingsrådgiver** | No measure found. 317 representantforslag in 2025–2026, a record; the study section got 178 requests from the parties in 2025 | Little help for the number of proposals | Background in minutes |
| **Næringsrådgiver** | No measure found for the role. The state's target of 11 billion kroner less a year by 2025 was missed (about 7, of which about 1 was a proposal still out for consultation) | New burdens are not subtracted | What changed for my members, and when |
| **Kommunejurist** | Yearly report on internal control to the kommunestyre (kommuneloven § 25-2) | Pressure between risk-based control and detailed sector rules | A register to check; what is law and what is only guidance |
| **Byggesaksleder** *(not among our roles)* | Three and twelve weeks per case; fees fall when late in the twelve-week cases. Simple cases took 21 days on average in 2025, up from 19 | No margin; backlog of illegal building | Time, supervision and the section together |

Sources: [Rødøy](https://www.rodoy.kommune.no/_f/p2/i4a1e18df-9000-4980-8147-a0288644f46c/ksak-2023_004-lederavtale-og-resultat-og-utviklingsplan-for-kommunedirektor-i-rodoy-kommune.pdf) and [Lier](https://www.lier.kommune.no/globalassets/organisasjon/radmannens-resultatavtale-2018.pdf) (read; two agreements, not a national picture), [SSB on kommune accounts](https://www.ssb.no/offentlig-sektor/kommunale-finanser/statistikk/kommuneregnskap/artikler/fortsatt-krevende-okonomi-i-mange-kommuner-tross-samlet-oppgang) (the advised level; snippet) and [SSB table 12134](https://www.ssb.no/statbank/table/12134) (counted 22 Dec 2026), [Stortinget](https://stortinget.no/no/Hva-skjer-pa-Stortinget/Nyhetsarkiv/Pressemeldingsarkiv/2025-2026/et-ar-med-hoy-aktivitet-pa-stortinget/) and [its study section](https://www.stortinget.no/globalassets/pdf/utredningsseksjonen/arsmelding-2025-for-stortingets-utredningsseksjon.pdf) (read), [the government on simplification](https://www.regjeringen.no/contentassets/30da48ba22334ba8820dd0284c123cda/no/pdfs/forenklingsarbeidet-for-naeringslivet-2021-2025.pdf) (read), [Oslo on time limits](https://www.oslo.kommune.no/plan-bygg-og-eiendom/skal-du-bygge-rive-eller-endre/behandlingstid-for-byggesak/) and [SSB on building cases](https://www.ssb.no/fysplan) (read), [KS on supervision and internal control](https://www.ks.no/contentassets/b831bfab9c314020a5cca8f0a38b7b86/Rapport-KS-internkontroll-AK-22-09-06.pdf) (read). Where the table says that no measure was found, we looked and did not find one.

## What a good decision takes

A decision is judged by how it was made, not by how it went. Six things are needed: a clear question, real alternatives, sound information, clear values, reasoning, and the will to act. "The overall quality of a decision can be no better than the weakest" ([SDG](https://sdg.com/decision-quality/), read; the authors sell advice on it, and we found no trial that proves the model).

What has evidence, and how strong:

| Finding | Strength | For us |
|---|---|---|
| Decisions with one course fail more often; half of 356 failed ([Nutt 1999](https://cebma.org/assets/Uploads/Nutt-1999-gecomprimeerd.pdf)) | Moderate to weak; observed, not tried | Two courses and "as today" |
| Asking people to consider the opposite reduced anchoring among 1,221 British public managers and employees ([study](https://repub.eur.nl/pub/127691), abstract) | Moderate | "Hva taler mot?" on every course; no number filled in beforehand |
| A simple page for each court's manager raised results in Chile's family courts; before, about a third (35 %) of the managers had never logged in to the old one ([trial](https://users.nber.org/~dlchen/papers/Information_Provision_and_Court_Performance_JLEO.pdf)) | Moderate; small trial | Few things, for one role |
| Explanations from AI do not by themselves stop people from trusting a wrong answer; claims that are cheap to check help ([meta-analysis](https://arxiv.org/html/2405.06087v2), [five studies](https://ar5iv.labs.arxiv.org/html/2212.06823)) | Moderate | The source's words beside each AI claim |
| Numeric ranges cost little trust; vague caveats cost more ([study](https://pmc.ncbi.nlm.nih.gov/articles/PMC7149229)) | Moderate; about trust, not decisions | "93–96", not "usikkert" |
| Structured reviews afterwards improve teams by about 25 % ([meta-analysis](https://cebma.org/assets/Uploads/Tannenbaum-Cerasoli.pdf)) | Fairly strong for teams; for policy *inference* | Keep the decision, look again |

We found no trial that shows dashboards improving political decisions. A page to look at is not enough.

Awareness of a situation has three steps: see what changed, understand what it means here, see what comes next (Endsley, [slides](https://ndia.dtic.mil/wp-content/uploads/2012/armaments/WednesdayEndsley.pdf), read). The model comes from cockpits and control rooms; using it here is *inference*.

## The test of our pages, 22 December 2026

The live site (build b1546d32), at 1440 px, one real task per persona. #413 was read in its branch and not opened as a page. Not done: a phone, a screen reader, real users.

| Task | Result |
|---|---|
| **Leader:** prepare a case on care for older people in Fyresdal | The figures are there and good: 78 residents over 80 today, 132 in 2040. The page has no decision, deadline, staff or alternative. The first chart stands 1,400 px down. The note is 10,000 characters and opens with the method |
| **Leader:** what is new for us? | Ten changed sections, and the words "Hva endringen gikk ut på, står ikke i dataene" |
| **Leader:** may we cut here? | Search for "kutt i barnehage": nothing. The law's duties and the cost stand on different pages |
| **Leader:** try an assumption in Lovlab | Opens with a 5 % cut filled in. The choice is lost on reload |
| **Utreder:** who is hit by a change? | Lovlab answers well, layer by layer. Nothing about alternatives |
| **Høringsinstans:** what can I answer now? | Not on the live site. #444 brings it |
| **Stortingsrådgiver:** background to a decision | Works. "Komitebehandling" four times with no explanation |
| **Næringsrådgiver:** forms that rest on a law | Works, with a filter. An empty answer explains itself |
| **Kommunejurist:** duties in a law | Works, with the sentence. No way to mark what is checked |
| **Every role's start page** | The same page with other words. The first screen is who you are and a search, not what is new or what to do |

**#413 is the largest step so far.** Fyresdal's AI summary names three decisions with alternatives from different fields, for and against, and what the AI is unsure of. Held against the six things, it lacks: "as today" as a choice; the same points for every course; who decides; and the law. Across the six summaries, three (Nesodden, Ålesund and Oslo) have a choice close to "as today" in one or more decisions, and no fact in any of them names a law, though law is what we know best.

## What we propose

**One idea carries the rest: the decision sheet (#464).** It opens with the question and not with the data.

| | What | Issue |
|---|---|---|
| 1 | The decision sheet: "as today" and real alternatives, compared on the same points, with the weakest point named | #464 |
| 2 | The legal room to act: must, may, how, and who supervises | #465 |
| 3 | What a change says, before and after, and "since you were last here" | #466 |
| 4 | Staff beside money | #469 |
| 5 | A calendar of what must be decided | #467 |
| 6 | "Sjekk saken": six questions for the paper, and a role for elected members | #468 |
| 7 | Keep the decision and look at it again | #470 |

**Faults found:** Lovlab's filled-in cut (#460), an unknown kommune number (#461), search that ends in nothing (#462), notes too long to use (#463).

**The order we would take:** the four faults; then the shared AI block (#307), which the sheet needs; then 1 and 2 together, for one decision (care for older people) in the six kommuner that have a summary. The rest follows what leaders say when they try it.

**What we would not build:** a total score, a "best" choice, a ranking of kommuner, or an urgency we made up. A score hides the weak point, and the weak point is what the reader must see.

**How we would know that it works:** not by visits. By asking leaders who used a sheet: did the paper have at least two real courses? Did it say who loses? Was it looked at again?

## What is uncertain

- No user has been asked. The interviews in #166 are the test of all this; three kommune leaders would change more than another round of reading.
- What leaders are measured on rests on two agreements.
- KS' figures on content are a model's scores.
- Most studies of decisions are from other countries and other kinds of work.
