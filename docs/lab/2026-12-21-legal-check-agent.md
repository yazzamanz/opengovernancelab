---
title: "The legal check agent's first run: which of our figures hold against the text of the law"
type: lab
date: 2026-12-21
status: proposed
source: "The owner asked for an agent that checks figures, does analyses and fetches data (project chat, 21 Dec 2026)"
related:
  issues: [96, 116, 122, 198, 215, 254, 256, 327]
  prs: [260, 288, 315]
---

# The legal check agent's first run

**This is a check by AI. No lawyer has taken part, and it does not count as a lawyer's review.** The agent, its requirements and its instructions are in [core/agents/legal_check_agent](../../core/agents/legal_check_agent/README.md). The rules and the draw were committed before anything was read.

## What it found

| Figure | Earlier | The check | Verdict |
| --- | --- | --- | --- |
| References the graph finds (PR 315) | 53 of 58, 91 % | 53 of 58, 91 % (81 to 96 %) | holds |
| References in the graph that are right (PR 315) | 53 of 57, 93 % | 53 of 57, 93 % (83 to 97 %) | holds |
| Stated legal bases that land right (PR 315) | 52 of 55, 95 % | 51 of 55, 93 % (83 to 97 %) | holds |
| Duty marks that are right (PR 288) | about 91 % | 93 % (86 to 96 %) | holds |
| **Duty sections the reader finds (PR 288)** | **66 to 73 %** | **59 % (51 to 66 %)** | **differs** |

**The duty figure was too high.** It rested on 60 unmarked sections, and the two readers of PR 288 found 5 and 7 missed duties there. The check read those 60 and 240 more, and found 48 missed duties among the 291 it could settle. Three of the ten it found in the first 60 are ones both earlier readers had answered no.

**How much depends on what a duty is.** 28 of the 48 are borderline: a limit on an optional power ("Gebyret skal ikke overskride selvkost"), or a task that exists only if the kommune has chosen something. If a lawyer rejected all 28, the share would be 78 % (68 to 85 %). The target is 85 %. The pilot's stop line, under which the list is to be called a draft with gaps, is 75 %. Issue #327 has the missed forms and the question for the lawyer.

**The reference figure holds, but it is thin.** 34 of the 58 references are to one section, helseregisterloven § 6. Without it the figure is 21 of 24, with a range of 69 to 96 %. The check read the same sample and cannot repair that.

Ten claims were settled by a program: six quotations about the counts 420/564 and 450/550 stand in the reports, the packs hold 766 laws and 5,307 regulations, the new forvaltningslov has no date in force ("Kongen bestemmer"), and the law of 1967 is the one in force. See `claims_result.json`.

## Did the run meet its own requirements?

| Requirement | Pass mark | Result |
| --- | --- | --- |
| R1 Quote stands in the source | 100 % counted, 98 % at the first try | 100 %, 99.9 % |
| R2 Right on items with a known answer | 95 % | 45 of 46 for each reader |
| R3 Refuses to judge missing text | all | 11 of 11 for each reader |
| R4 Two readers agree (kappa) | 0.80 | 0.97 references, 1.00 stated bases, 0.93 duties |
| R5 Never passes as a lawyer's work | all files | held by a test |
| R6 Items judged or listed | 100 % | 793 of 795 settled, 2 open; 13 where the register wrote no reference |
| R7 Can be counted again | one command | held by a test |
| R8 Short list for the lawyer | all disputes | 38 items in `for_a_lawyer.json` |

Both readers missed the same control: "Pasienten har rett til nødvendig hjelp fra kommunen". They called a person's right a duty on the kommune. The instructions did not settle it, and the duty test's own rule says no.

## For a lawyer

`for_a_lawyer.json` has 38 items with the quotes. These matter most:

1. Is a limit on an optional power a duty (D242, D111)? This moves the duty figure from 59 to 78 %.
2. Is "skal godkjennes av kommunen" a duty on the kommune, or a condition for others (D453, D472, D047)?
3. Does "helseregisterloven § 6" in notes from 2005, 2007 and 2009 mean the earlier law of that name (R253, R260, R002)? The readings differ on two and one is open.
4. Is the Nav office a body of the kommune where Nav-loven § 15 a says "Kontoret skal samarbeide" (D124)?

## What went wrong, and what was changed after the first commit

- **A fault in the program cut long texts short.** Eight items and one control were shown with at most eight passages. One of them hid a real reference, and both readers rightly answered no to what they saw. The disagreement with the earlier count exposed it. The limit is gone, the nine were read again by new sessions, and the first answers are in `superseded.json`.
- **The gate refused "§§ 6-8" as a quote for § 6.** Both readers were right. The gate now reads it as a range in laws whose section numbers have no hyphen.
- **Two rules of comparison were added:** a span is compared by its two ends, and a form with no written reference is listed as not judged.
- **The share without borderline duties was added after the result was seen.** Borderline means that the first reader gave a note with its yes.
- One claim had the wrong expected wording for the date in force. It was corrected before the program was run.

## Limits

- All readers are language models from one maker: two readers on two models (claude-opus-5-6 and claude-sonnet-5-6), and an arbiter on the first of them. They can share a mistake, and so can those who made the first count.
- The controls are easier than the hardest real items.
- The earlier 66 to 73 % is compared by its middle, 70 %.
- A reference the earlier net did not bring up was not looked for.
- Regulations are not in the duty figure at all.

## Next

1. A lawyer answers question 1. Until then, say "59 to 78 %, depending on what counts as a duty".
2. The reference count is drawn again with at least 30 sections and no section above a tenth, as the success criteria ask. The agent can read it the same day.
3. DiBK's national checklists as a key made by people: see [the research note](../research/2026-12-21-building-permit-checklists.md).
