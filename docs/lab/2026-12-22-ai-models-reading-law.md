---
title: "How well four AI models read Norwegian law: duties on a kommune, and which section a check rests on"
type: lab
date: 2026-12-22
status: proposed
source: "Lovdata's open packs gjeldende-lover and gjeldende-sentrale-forskrifter, fetched 22 December 2026; DiBK's national checklists for building permits, read 21 December 2026"
related:
  issues: [122, 215, 327, 331]
  prs: [330, 353, 476]
---

# How well four AI models read law

**Use Opus 5.6 to read law for duties, and Fable 5.2 as the second reader.** The two cannot be told apart in this test, and Opus costs half as much: 4 USD per million tokens in and 20 out, against 8 and 40 for Fable ([Anthropic's price list](https://platform.claude.com/docs/en/about-claude/pricing), read 22 December 2026). Measured against the same key, both find nearly twice as many duties as the word rules.

**The key for duties is made by the models themselves, so those figures show agreement with that key, not how often a model is right in law.** No lawyer has judged a section, and every label is unreviewed. The key for matching was made by people at DiBK.

## Finding duties on a kommune

400 sections, 200 of laws and 200 of central regulations, drawn by hash from those that name a kommune or a body of one. None was labelled before. The 100 marked sections are 50 of each kind, and the 300 unmarked are 150 of each. Each model got the same question and texts, in batches of 80, and was not told what the word rules or the other models said.

| Reader | Finds the duties in the key | Its yes answers that the key shares | Differs from the key, of 400 | Differs, of the 337 clear ones |
| --- | --- | --- | --- | --- |
| Fable 5.2 | 178 of 180, 99 % (96 to 100) | 98 % (95 to 99) | 5 | 0 |
| Opus 5.6 | 176 of 180, 98 % (94 to 99) | 98 % (95 to 99) | 7 | 0 |
| Sonnet 5.6 | 174 of 180, 97 % (93 to 98) | 95 % (91 to 97) | 15 | 1 |
| Haiku 5.5 | 163 of 180, 91 % (85 to 94) | 92 % (87 to 95) | 31 | 6 |
| Word rules, version 2 | 94 of 180, 52 % (45 to 59) | 94 % (88 to 97) | 92 | 54 |

Ranges are Wilson, 95 per cent. The sample holds as many marked sections as it does to give both groups enough rows. Weighted to all sections that name a kommune, the word rules find about 52 per cent of the duty sections in laws and 45 per cent in regulations.

**Stability.** 80 sections were read twice. Fable, Opus and Sonnet gave the same yes or no every time. Haiku changed 2.

## A gap no earlier test covered

100 more sections never name a kommune, but stand in a law or regulation where the word rules find other kommune duties. They were read with the document's own sections on scope and responsibility beside them.

- Laws: 1 of 50 puts a duty on a kommune, from a pool of 4,912.
- Regulations: 6 of 50 (6 to 24 per cent), from a pool of 4,779.

That is some 670 sections in all if the shares hold, and the range is wide. Every earlier figure for how much the word rules find leaves these out, so the true share is lower than stated.

## Matching a check to its section

60 points from DiBK's checklists, each to be matched to one of 200 sections of plan- og bygningsloven, SAK10 and TEK17. People at DiBK made this key, not an AI.

| Model | First answer in the checklist's basis | One of up to two answers |
| --- | --- | --- |
| Fable 5.2 | 45 of 60 | 50 of 60 |
| Opus 5.6 | 46 of 60 | 50 of 60 |
| Sonnet 5.6 | 48 of 60 | 49 of 60 |
| Haiku 5.5 | 48 of 60 | 49 of 60 |

The differences are too small to rank the models. On 9 points all four gave the same section and the checklist names another. In several of these the models chose the more specific section, for example SAK10 § 5-2 on what a neighbour notice must hold, where the checklist cites plan- og bygningsloven § 21-3. So about 80 per cent is a floor for how often they are right, not a measured error rate.

## What limits the result

- **The key is partly the models' own.** On 361 of the 400 sections all four agree, and that answer stands as the key. An error they share is not seen. The session that ran the test, Opus 5.6, read 43 of the agreed answers, with the answer in view: all 6 where the word rules say yes, and 37 drawn at random. It found 42 that hold and 1 that can be argued. This is not a check from outside the models. The rows are marked `spot_check` in `duties.json`.
- **Opus settled the rest.** The other 39 were settled by the session that ran the test, which is itself Opus 5.6. It read the texts without seeing which model said what, but it may lean towards Opus. It also marked which of them are borderline, and called 32 of the 39 so.
- **Against the majority of the other three**, over all 500 sections, Fable and Opus each differ on 14, Sonnet on 19 and Haiku on 37. This uses no judge, and gives the same order.
- The model versions are what each reader said it runs as.
- All four are from one maker. Models from others were not tested.
- Rundskriv were not tested.

## For a lawyer

The 45 sections where the models disagree are those with `settled_by` other than `all_agree` in `duties.json`. Most turn on four questions: is a limit on something the kommune may choose to do a duty; is a rule on who can be employed or elected a duty on the kommune; does a duty on "vegmyndigheten" or "ansvarlig myndighet" count; and does a duty on everyone count.

## Files

`core/ontology/lab/model_reading_test/` holds the two questions word for word, each model's yes or no for every section, its sections for every checklist point, the 200 candidate sections and the key. What each model said on `borderline`, `kind` and `quote` is not kept here. The runs themselves are not logged.

`python core/ontology/lab/run_model_reading_test.py` makes the figures again. With `draw GRAPH.json` it draws the 500 sections again from the graph of the same packs: by hash with a fixed salt, leaving out what earlier tests had labelled. The sections went to the models in batches of 80, and 50 for those that never name a kommune. The choice of the 60 checklist points has no script: at most three per section, by hash, without the points on plan- og bygningsloven § 21-4, whose references are known to be out of date (#331). Neither asks a model.
