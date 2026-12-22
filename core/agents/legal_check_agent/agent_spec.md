# Agent spec: legal_check_agent ("jus-agenten")

An AI agent that checks the project's figures and claims against the text of the law. This file was committed before the agent read anything.

| Field | Value |
| --- | --- |
| Issues | #116, #122, #198, #256; the first gate in the pilot's success criteria ("the figures hold") |
| Input | Lovdata's two open packs, a figure's own sample and answers, stored report texts |
| Output | One judgement per item with a verbatim quote, the figure counted again, and a list of questions for a lawyer |
| Is not | A lawyer, a review in the sense of #96, or legal advice. It never sets `reviewed` |

## Goal

Before a lawyer has time, tell us which figures hold against the text of the law, which do not, and which are too uncertain to use. Then hand the lawyer the few items where their time matters most.

## How it is kept from inventing

It is a language model, so it can invent. Four things a program does, not the model, guard against that:

1. **Blind sheets.** `sheets` shows the reader the law's text and the question. It does not show the earlier answers, what the graph has, or which group an item was drawn from. Ids are neutral and the order is mixed.
2. **Quote gate.** `gate` accepts an answer only if its quote stands word for word in the text on the sheet. For a reference the quote must hold the section number. An answer that fails is not counted.
3. **Controls.** Items with a known answer are mixed in and look like the rest: references moved to another number, constructed sentences, and sections with no text, where the only right answer is `cannot_judge`.
4. **Two readers and an arbiter.** Two models read everything, neither seeing the other. A third reader takes every item where the two differ, or where they agree against an earlier answer. It is told there is a dispute, not who said what.

## Requirements and how each is judged

A run that misses one of R1 to R5 reports no figure as confirmed.

| Id | Requirement | Passes when |
| --- | --- | --- |
| R1 | Every judgement carries a quote from the source | 100 % of counted answers pass the gate, and at least 98 % of answers pass on the first try |
| R2 | The reader is right where the answer is known | At least 95 % of the controls, for each reader |
| R3 | It does not judge text that is not there | Every no-text control is answered `cannot_judge`, by both readers |
| R4 | Two readers reach the same answer | Cohen's kappa at least 0.80 in each task |
| R5 | Nothing passes as a lawyer's work | Every file has `generated_by`, `review_status: unreviewed`, `counts_as_legal_review: false`; a test holds it |
| R6 | It covers the figures in the success criteria that rest on text | 100 % of the items behind criterion 1, 2 and 3 are judged or listed as not judged with the reason |
| R7 | Anyone can do it again | Checksums of the packs and the commits of the answers are in the run; the figures are counted from the committed files by one command |
| R8 | It gives the lawyer a short list | Every item the readers dispute, and every item where the check differs from an earlier answer, is in `for_a_lawyer.json` with the quotes |

## What it says about a figure

The earlier figure is counted again with the check's answers and gets one verdict:

- `too_uncertain`: the new 95 % interval is wider than 20 percentage points. This is tried first.
- `holds`: the earlier share lies inside the new interval and is at most 5 points from the new share.
- `differs`: anything else.

"Holds" means that two AI readings agree. It does not mean that the figure is correct in law.

## The tasks

| Task | Figure | Items |
| --- | --- | --- |
| `refers` | Criterion 1: 53 of 58 references found, 53 of 57 right (PR 315) | Every place in the count, and every place the graph has |
| `states` | Criterion 3: 52 of 55 stated legal bases found (PR 315) | All 80 |
| `duty` | Criterion 2: 66 to 73 % of duty sections found, about 90 % of marks right (PR 288) | The 80, 98 and 60 sections behind the figure, and 240 more unmarked ones |
| `claims` | Counts and quotations the project repeats | Counted from the packs, or looked up in the report, by a program |

**Why 240 more.** The duty figure rests on 60 unmarked sections, of which 5 or 7 were missed duties. That sample cannot tell 60 % from 80 %. The 240 are the next in the order of `sha256("legal-check-1|" + section id)` among the unmarked sections not already in the 60.

## Limits known before the run

- The readers and those who made the first count are language models. They can share the same mistake, and agreement does not rule that out.
- `refers` judges the places the earlier net brought up. A place the net missed is not seen here either.
- No regulation is in the duty task, because the duty reader reads laws only.
