---
title: "More kommune duties in laws and regulations: further word rules, and a reading by two AI models"
type: lab
date: 2026-12-22
status: proposed
source: "Lovdata's open packs gjeldende-lover (sha256 2668bc57…) and gjeldende-sentrale-forskrifter (sha256 621e94d7…), fetched 22 December 2026, NLOD 2.0"
related:
  issues: [122, 327, 375, 594]
  prs: [353, 476]
---

# More kommune duties: further rules, and a reading by AI

**The lists have most of the duties in sections that name a kommune, and almost none in sections that do not. Against an outside register, about 8 in 10 of the duties in laws are on the lists, and about 65 per cent of those in six regulations.** The figures rest on readings by AI models. No lawyer has judged a section, and every row is unreviewed.

*Corrected 24 December 2026 (issue #594).* This note first opened with "about 97 per cent in laws and 99 in regulations". That holds only for sections that name a kommune, against a key made by the same kind of model that found the rows. It was too easy to read as the share of all duties. See [the check against a delegation register](2026-12-24-kommune-duties-against-a-delegation-register.md).

## What was done

1. **Further word rules** (`ogl_ontology.duties.otherwords`) for forms the first reader does not know: "Kommunen gir tillatelse", "Kommunen er ansvarlig for", "Fylkeskommunen er klageinstans", "kan ikke", and duties on bodies such as valgstyret. They add 138 sections of laws and 166 of regulations.
2. **A reading by Opus 5.6** of all 4,407 sections that name a kommune or a body of one and that the first reader does not mark. It calls about three in ten a duty.
3. **A second reading by Fable 5.2** of every section Opus called a duty or a borderline case, every section the new rules mark, and 240 Opus had said a clear no to. Fable was not told which was which.
4. **Only sections both call a duty are used:** 1,152, of which 464 in laws and 688 in regulations. 559 of them are borderline by at least one of the two.

The models and the question were chosen by the benchmark in [How well four AI models read Norwegian law](https://github.com/yazzamanz/opengovernancelab/pull/476) (PR #476). The rules were fixed before anyone who wrote them saw the test sample or an answer.

| Not on the first list | Laws | Regulations |
| --- | --- | --- |
| Found by AI only | 332 | 529 |
| Found by AI and the further rules | 132 | 159 |
| Found by the further rules only | 6 | 7 |
| **In all** | **470 in 113 laws** | **695 in 263 regulations** |

## What was measured

Only for sections that name a kommune, on the 400 sections of the shared sample, 200 of laws and 200 of regulations, drawn by hash and never read before. Each group is weighted to its size.

| | Laws: found | Laws: right | Regulations: found | Regulations: right |
| --- | --- | --- | --- | --- |
| First reader | 52 % | 96 % | 45 % | 92 % |
| With the further rules | 65 % | 97 % | 59 % | 92 % |
| With the AI finds too | 97 % | 97 % | 99 % | 94 % |
| The same, borderline cases left out | 100 % | 97 % | 100 % | 95 % |

"Found" is the share of the sections with a duty that are marked. "Right" is the share of what is marked that has one.

- **The further rules alone:** of all 304 sections they mark, Opus calls 297 a duty and Fable 292; both do so for 291.
- **What Opus says no to:** Fable found 1 duty among the 240, a borderline one.
- **Where the two disagree:** 127 sections. They are in `for_a_lawyer.json`, and on no list unless a rule found them.

## What limits it

- **QA got a lower share of right AI finds.** QA, another AI session, read 15 of the AI finds, drawn with a fixed seed (PR #481): 10 are clear duties, 2 say who has authority, and 3 are not duties. That is about 67 %, or 80 % if rules on authority count, against the 97 and 94 % above, which are for all that is marked. The 3 are among the 5 marked as borderline. Of 10 finds by the further rules, all 10 were duties. The samples are small, and no lawyer has read them. The page gives these counts for the finds. It does not repeat the "right" figures from the table above, since a key made by the same kind of model does not measure how often they are right.
- **The figures are probably too good.** The two models that found the sections are among the four that made the key, and Opus settled the 39 where the four differed. An error they share is not seen. A lawyer's reading of a drawn sample is the test that is missing.
- **Sections that never name a kommune are not read.** Of 100 such sections, in documents with other kommune duties, 7 had a duty (PR #476). That would be some 670 sections, most of them in regulations, and the range is wide. *Corrected 24 December 2026:* this note went on to say that the lists would then have roughly nine in ten of the duties in laws and seven in ten of those in regulations. Both were too high: the check against a register gives 79 and 65 per cent.
- **Nearly half of the AI finds are borderline:** mostly limits on something the kommune may choose, or duties that hold only when it has chosen something. The page marks them. Whether they count is a question for a lawyer, and the answer moves the totals a lot.
- A section is counted once however many duties it has. These are not the units of the outside counts (420/564 and 450/550), which are tasks.
- Local regulations, delegations and instructions are not read.
- The kind of duty, the reporting duties and the supervision list rest on the first reader's sections and do not cover the new ones.

## How it stands in the data

The new rows are in a table of their own, `more_duty`, and never in the first list or its counts. Each says whether rules or a model found it. A row by a model has both models, the day, the words of the section it points at, and "Funnet av KI" beside it on the page. The finds are stored in `core/publish/drafts/duty_finds.jsonl`; the build calls no model. When a section changes so that the words no longer stand in it, the find falls out by itself and is counted in the build's notes. It is not replaced until someone runs the reading again.

One find was dropped before it was stored: the words the model quoted are in the section's heading and not in its text.

## Corrected 1 January 2027

A third reading of all the finds (the notes of 31 December 2026, `docs/lab/2026-12-31-kommune-duties-rows-*.md`) named finds that are not a kommune's duty. Each was read again against the law text of 1 January. 18 were taken off: 7 in the two acts that are in force on Svalbard only, 8 duties of the fastlege, and 3 that are a person's or an applicant's. One was moved, since its section has a new number. `core/ontology/lab/duty_third_reading/corrections.json` says why for each.

Kept, though the third reading put them on somebody else: the exams in private schools, because § 6-26 of that regulation gives the host kommune or host fylke the exams; the child welfare institutions, because § 1 covers those a kommune runs; and the sections on reporting payments, which bind a kommune that pays. All of these are marked as borderline. Finds in rules that have done their work, such as the fish-farming rounds, also stay: they are in force as text, and the page cannot yet say that a duty is over.

## Files

`core/ontology/lab/duty_other_words_test/` has every answer. `python core/ontology/lab/run_duty_other_words_test.py GRAPH.json` makes the figures again; those by the shared key need PR #476. The reading took 74 batches of up to 80 sections: about 4.8 million tokens for Opus and 2.0 million for Fable.
