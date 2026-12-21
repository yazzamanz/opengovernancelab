---
title: "Backlog, groomed 21 Dec 2026: what builds on what, and the order of work"
type: notes
date: 2026-12-21
status: draft
source: "the owner's standing brief to the builder session on 21 Dec 2026 (groom the backlog, weigh value against effort, know what builds on what); written by the builder session (AI) from an audit of main and the open issues, spot-checked by hand"
related:
  issues: [8, 9, 10, 13, 14, 16, 18, 36, 37, 96, 116, 117, 118, 119, 121, 123, 124, 125, 127, 147, 157, 160, 161, 162, 174, 176, 179, 180, 181, 182, 183, 185]
  prs: [177, 184, 186, 187]
---

# Backlog, groomed 21 Dec 2026

The order of work the builder session follows, and why. It is a snapshot as of 11:30 UTC on 21 Dec 2026; `gh issue list` and `gh pr list` say what holds now. No reader reports (label `feedback`) had come in when this was written.

## 1. State at the time of writing

- Merged and live: PR 177 (#174, "hjemmel i" read in running text) and PR 184 (#127, a link to a chapter lands on the chapter). PR 184's first production build on Netlify failed with exit code 2 and passed when the owner built the same commit again. The log of the failed build was not yet read, so the failing step is not known.
- In QA: PR 186 (#179, the portal page kept as parts that the export joins) and PR 187 (#183, the pinned Lovdata packs of 19 Dec 2026 and the counts that move with them). PR 187 must be merged while Lovdata still serves that pair of packs.
- Closed in the closing round, each with evidence in a comment: #37, #117, #118, #123.
- New: #182, #183 and #185 (the full-screen Explore view, which the owner ranks high; the design is first tried in a prototype outside the repository).

## 2. Close or correct: done, or done but for a small remainder

| Issue | State on main | Proposed action |
| --- | --- | --- |
| #119 section history | mostly: the page does not say from which year the list is complete | small fix, then close |
| #124 word search | mostly: nynorsk documents and common words are not explained; nynorsk Grunnloven is missing | small fix, then close |
| #125 snapshot and deploy | mostly: the nightly hook is outside the repository | write down what holds, then close |
| #116 what refers to a section | mostly: a hand-made baseline for 5 sections needs a person | keep open for the person's part only |
| #121 consultation to vote | mostly: the consultation step is missing; the weekly read (PR 148) must first fill data | wait for data |
| #10 DFØ connector | mostly: state accounts are not read | rewrite to what remains |
| #16 population groups | mostly: table 11642 was replaced by 12003 | write down the substitution, then close |
| #18 impact demo | mostly: state budget amounts are missing | rewrite: depends on #12 and #14 |

Several epics (#9, #13, #14, #17, #19, #23) are partly done under other numbers. Each should be rewritten to say what remains.

## 3. What builds on what

```
#125 build and deploy ─┬─ everything on the portal
law graph (#127, #174) ─┬─ section page, lab, screening, #161 Utreder, #116
                        └─ #157 how a service is delivered (regulations under a section)
#179 portal as parts ─┬─ #185 Explore view
                      └─ every later portal change (#161, #181, #119, #124)
#13 KOSTRA (more tables) ─ #147 more service areas ─┬─ #160 Kommuneleder (more tiles)
                                                    ├─ #14 state transfers → KOSTRA ─ #18 state amounts
                                                    └─ #157
#10 DFØ ─ #12 budget ↔ law ─ #18
#9 service types ─ #96 review screen ─ #122 duties (regulations), #9 review, #17 levels
PR 148 weekly read ─ data over some Sundays ─ #121 consultation step ─ #162 Høringsinstans
#151 forarbeider, #152 rundskriv ─ #161 (full form), #163 Stortingsrådgiver
```

## 4. Value against effort: the order

Value is weighed by the personas in rank (Kommuneleder, Utreder, Høringsinstans), by correctness (nothing on the page claims more than the data), and by how much a change lowers the cost of later work.

| # | Item | Value | Effort | Why now |
| --- | --- | --- | --- | --- |
| 1 | PR 186 (#179) and PR 187 (#183), in QA | high leverage; main's CI depends on 187 | done | finish |
| 2 | #185 Explore view | high: the owner's priority | L | after #179; the design settles in the prototype first |
| 3 | #161 Utreder workspace: the lab as a stepwise case | high: rank 2 persona, data in place | M | rests on #174 and #179 |
| 4 | Closing round (#119, #124, #125) | medium: an honest backlog | S each | between bigger items |
| 5 | #176 QA scripts in the repository | medium: QA can run anywhere | S–M | QA asked |
| 6 | #180 a guard on the report function's volume | medium: risk grows with traffic | S | before any launch |
| 7 | #147 more service areas | high for Kommuneleder; unlocks #14 and #157 | M | after #13's tables |
| 8 | #121 consultation step, then #162 Høringsinstans | high: rank 3 persona | M + M | once PR 148 has data |
| 9 | #157 how a service is delivered | medium | M | after #147 |
| 10 | #181 small portal things | low each | S | fill gaps |

## 5. Waiting on the owner or a person

- #36: which form of law id is canonical. Small once decided.
- #8: whether to build suggested legal bases at all. Large.
- #96: who reviews. This also blocks review in #9 and #122.
- #116: a person counts the baseline.
- #166: interviews; a person opens the doors.
- #151–#153, #165, #171: each has open questions for the owner (sources, hosting, storage).
- AGENTS.md §2 says the portal is one file; after PR 186 it is parts in `site/portal/src`. That file is the owner's to change.

## 6. Spending the token budget

- One pull request in QA and one in progress at a time; each of one kind.
- No research fan-out unless asked, and no polling: QA and GitHub events wake the builder, with an hourly check as the fallback.
- A closing round costs little and makes the backlog true, so priorities are read off the real state.
