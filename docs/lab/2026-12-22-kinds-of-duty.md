---
title: "Kinds of duty: what the rules say a marked sentence asks of a kommune, and how often they are right"
type: lab
date: 2026-12-22
status: proposed
source: "Lovdata's open packs gjeldende-lover and gjeldende-sentrale-forskrifter as published on 22 December 2026 (sha256 2668bc57…, 621e94d7…); the kinds and levels as listed in issue #271 from Lund & Co/BDO for KS 2024 and DFØ 2024:11"
related:
  issues: [122, 198, 217, 234, 271]
---

# Kinds of duty

**Each of the 2,048 sentences the duty reader marks now has a kind and a level in the result chain, or `unknown`. In a test on 155 sentences, drawn from candidates the builder had not read when writing the rules, about 7 in 10 of those given a kind got the right one.** The kinds are drafts. No lawyer has judged a sentence.

The rules are in `ogl_ontology.duties.kinds`, the SKOS list in `duties/data/duty_kinds.json`, and the test in `core/ontology/lab/duty_kind_test/`. The kinds are rules over words; no model gives them.

## The count

| Kind | Sentences | Right, builder | Right, second reader | Read |
| --- | --- | --- | --- | --- |
| Process | 778 | 12 | 11 | 15 |
| Task ("sørge for") | 556 | 8 | 8 | 15 |
| Documentation | 122 | 13 | 13 | 15 |
| Organisation | 85 | 12 | 11 | 15 |
| Supervision | 59 | 11 | 11 | 15 |
| Plan | 52 | 15 | 15 | 15 |
| Competence | 39 | 14 | 14 | 15 |
| Right | 32 | 12 | 12 | 15 |
| Norm | 19 | 5 | 13 | 15 |
| Appeal | 7 | 5 | 5 | 5 |
| Unknown | 299 | 8 | 8 | 15 |

Weighed by how many sentences each kind has, 0.72 (builder) and 0.69 (second reader) of the sentences given a kind got the right one. The two readers agree on the kind of 141 of the 155 sentences. With 15 sentences a kind, each share is uncertain by some 20 to 25 percentage points either way.

The level was right in 119 (builder) and 126 (second reader) of the 155, and in 124 by QA's reading. `activity` was right in 76 of 80 by both readers, `service` in 14 of 19, `input` in 19 and 27 of 30. Where the rules said `unknown`, the readers found a level in 16 and 17 of 26.

**A third reading.** The project's QA session later judged the same 155 sentences without seeing these answers (review of PR 369): 0.66 of the sentences given a kind got the right one, weighed the same way. It gives the same kind as the builder on 137 and as the second reader on 147. It finds 12 of the 15 norms right.

## The overview

Candidates (sections) of each kind. A section with sentences of two kinds is counted under both, and laws and regulations are not added.

| | Laws (514) | Regulations (719) |
| --- | --- | --- |
| Task | 199 | 200 |
| Right | 20 | 5 |
| Norm | 2 | 9 |
| Competence | 15 | 21 |
| Process | 197 | 348 |
| Documentation | 29 | 76 |
| Organisation | 39 | 30 |
| Plan | 36 | 12 |
| Supervision | 20 | 30 |
| Appeal | 0 | 6 |
| Unknown only | 64 | 113 |
| **Level** input / activity / service / unknown only | 17 / 280 / 140 / 115 | 30 / 448 / 111 / 169 |

## What goes wrong

- **Task is the weak kind.** "Sørge for" stands before almost anything. Of the 7 wrong by both readers, 4 are procedure ("sørgje for at eigarar blir gjort kjent med vedtaket"), 2 organisation and 1 cut off.
- **Norm depends on one question.** Eight of the 15 are the smallest size of a kommunestyre or fylkesting (kommuneloven § 5-5). The builder calls that organisation, the second reader a norm. A person should decide; the test's README proposes a rule for the next count.
- **Checking papers is not supervision.** "Kontrollere" is read as supervision unless a few words say otherwise, and 3 of the 4 wrong are checks in the kommune's own case.
- **Unknown hides duties.** 7 of 15 state one, with a verb the rules do not know ("rangere", "tildele").

**For version 2**, faults all three readings agree on:

- "Sørge for at X samarbeider" is organisation, not a task.
- "Kontrollere at" and "kontrollere om" in the kommune's own case are process, not supervision.
- "Gi informasjon om retten" is process, not a right.
- "Ha fagutdannet biblioteksjef" is competence, not organisation.
- "Opprette og føre register" is documentation, not organisation.

The rules were not changed after the labels were read. A change needs a new version and a new draw.

## How the test was kept apart

The candidates were split by checksum. The rules were written from about 5 in 16 of them, and the test was drawn from the rest. By the builder's own account the drawn sentences were judged after the rules and the draw were finished. The history cannot show it: the builder's 155 answers were committed 27 seconds after the draw.

**The test is not wholly apart from the rules.** Before writing them, the builder had seen a list of the words that most often stand after the marked words, counted over all candidates, the test's too. The builder also knew the rules when judging. The second reader is a separate AI agent, started by the builder, that got the question and the sentences only. It is not the project's QA session. `core/ontology/lab/duty_kind_test/README.md` lists what the builder had seen.

## Choices to review

- **Supervision and appeal are the kommune's own duties.** Lund & Co/BDO mean the state's supervision of kommuner and the state as appeal body. The state's supervision is in `supervision_power` (#234).
- **The level follows from the kind**, but for a task and a right. That organisation is `activity` and not `input` is the project's own choice.
- **A section can have several kinds.** It is counted under each, so the counts do not add up to the number of sections.

## Not done

- **The test against DFØ 2024:10** that issue #271 asks for. The change tables are in a PDF on regjeringen.no, at an address of a shape no connector uses, and rule 2 in AGENTS.md says not to fetch such by program. Someone with the PDF can type the tables in.
- Review by a lawyer (#96).
